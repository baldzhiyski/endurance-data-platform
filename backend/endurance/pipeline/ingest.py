"""Land provider payloads in the raw layer, then refresh the activities they describe.

Data moves through three layers, often called bronze, silver and gold:

    raw.activity_payloads   every payload as received, never changed     (this module)
    activities              one clean row per activity, built from raw   (this module)
    marts.*                 tables for reports, built with SQL by dbt    (backend/dbt)

One ingest, step by step. Three payloads arrive: one new, one edited since
last time, one unchanged.
    1. hash each payload; a hash already stored for that activity = unchanged
    2. insert the new and the edited payload into raw            -> 2 rows
    3. normalize those two and upsert them into activities       -> 2 rows
    4. move the cursor to the newest start time received
    -> IngestResult(received=3, landed=2, unchanged=1, saved=2, rejected=0)

Running it again with the same three payloads lands nothing and changes nothing.

Cleaning happens in Python (normalize_activity), not in SQL, so the API, the
demo season and this pipeline share one set of rules. dbt starts from the
clean activities table.
"""

import hashlib
import json
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, cast

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import distinct_on, insert
from sqlalchemy.ext.asyncio import AsyncSession

from endurance.domain.errors import InvalidActivityError
from endurance.domain.training import Activity, ActivitySummary, normalize_activity
from endurance.sources.strava.mapping import to_summary
from endurance.storage.models import ActivityRow, IngestionCursor, RawActivityPayload
from endurance.storage.repository import SqlActivityRepository

Payload = Mapping[str, Any]

# The payload shape this code writes. A future Strava format would get version
# 2 and its own parser, while version 1 rows stay readable.
SCHEMA_VERSION = 1

# How to read each source's payload. Demo payloads already are summaries.
PARSERS: dict[str, Callable[[Payload], ActivitySummary]] = {
    "demo": lambda payload: cast(ActivitySummary, dict(payload)),
    "strava": lambda payload: to_summary(dict(payload)),
}

# Re-read this much before the cursor, to pick up activities edited at the
# provider shortly after they were uploaded (a renamed run, a fixed sport).
OVERLAP = timedelta(days=3)

# Rows per INSERT. PostgreSQL accepts at most 32,767 parameters per statement,
# and each row here uses 6.
BATCH_SIZE = 1000


@dataclass(frozen=True)
class IngestResult:
    received: int  # payloads passed in
    landed: int  # new raw rows: new activities and new versions of known ones
    unchanged: int  # payloads identical to a version already stored
    saved: int  # activities written to the activities table
    rejected: int  # landed payloads the domain rejects, e.g. a negative duration


def payload_hash(payload: Payload) -> str:
    """A fingerprint of the payload's content, independent of key order.

    payload_hash({"id": 1, "distance": 10.0})
    == payload_hash({"distance": 10.0, "id": 1})   # same content, same hash
    != payload_hash({"id": 1, "distance": 10.5})   # any edit, new hash
    """
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


def window_start(cursor: datetime | None, now: datetime, backfill_days: int) -> datetime:
    """Where the next import should start reading.

    First import (no cursor): the backfill window.
        window_start(None, now=1 Dec, backfill_days=180)    -> 4 Jun
    Later imports: from shortly before the newest activity already received.
        window_start(28 Nov 06:31, now=1 Dec, ...)          -> 25 Nov 06:31
    """
    if cursor is None:
        return now - timedelta(days=backfill_days)
    return cursor - OVERLAP


async def ingest(
    session: AsyncSession,
    athlete_id: int,
    source: str,
    payloads: Iterable[Payload],
    now: datetime | None = None,
) -> IngestResult:
    """Land payloads in raw, then rebuild the activities whose payload changed."""
    received = list(payloads)
    landed_ids = await land(session, athlete_id, source, received)
    activities, rejected = await _parse_latest(session, athlete_id, source, landed_ids)
    saved = await SqlActivityRepository(session).save_activities(athlete_id, source, activities)
    await _advance_cursor(session, athlete_id, source, activities, now or datetime.now(UTC))
    return IngestResult(
        received=len(received),
        landed=len(landed_ids),
        unchanged=len(received) - len(landed_ids),
        saved=saved,
        rejected=rejected,
    )


async def land(
    session: AsyncSession, athlete_id: int, source: str, payloads: Sequence[Payload]
) -> set[int]:
    """Insert payloads not stored yet. Returns the source ids that got a new raw row.

    ON CONFLICT DO NOTHING skips a payload whose hash is already stored for
    that activity, and RETURNING reports only the rows really inserted:
        land(..., [run_1042_v1, run_1043])   -> {1042, 1043}
        land(..., [run_1042_v1, run_1043])   -> set()        nothing new
        land(..., [run_1042_v2])             -> {1042}       an edit
    """
    rows = [
        {
            "athlete_id": athlete_id,
            "source": source,
            "source_id": int(payload["id"]),
            "schema_version": SCHEMA_VERSION,
            "payload": dict(payload),
            "payload_sha256": payload_hash(payload),
        }
        for payload in payloads
    ]
    landed: set[int] = set()
    for start in range(0, len(rows), BATCH_SIZE):
        statement = (
            insert(RawActivityPayload)
            .values(rows[start : start + BATCH_SIZE])
            .on_conflict_do_nothing(constraint="uq_raw_payload_version")
            .returning(RawActivityPayload.source_id)
        )
        landed.update(await session.scalars(statement))
    return landed


async def rebuild(session: AsyncSession, athlete_id: int, source: str) -> IngestResult:
    """Throw away an athlete's activities from one source and rebuild them from raw.

    Proves the raw layer is complete: after a rebuild the reports show the
    same numbers as before. Useful after a fix to normalize_activity, too.
    """
    await session.execute(
        delete(ActivityRow).where(
            ActivityRow.athlete_id == athlete_id, ActivityRow.source == source
        )
    )
    activities, rejected = await _parse_latest(session, athlete_id, source, None)
    saved = await SqlActivityRepository(session).save_activities(athlete_id, source, activities)
    return IngestResult(received=0, landed=0, unchanged=0, saved=saved, rejected=rejected)


async def read_cursor(session: AsyncSession, athlete_id: int, source: str) -> datetime | None:
    """The newest start time ingested so far for this athlete and source, if any."""
    cursor = await session.get(IngestionCursor, (athlete_id, source))
    return None if cursor is None else cursor.high_watermark


async def forget(session: AsyncSession, athlete_id: int, source: str) -> None:
    """Delete everything ingested for an athlete from one source: raw, activities, cursor."""
    for table in (RawActivityPayload, ActivityRow, IngestionCursor):
        await session.execute(
            delete(table).where(table.athlete_id == athlete_id, table.source == source)
        )


async def _parse_latest(
    session: AsyncSession, athlete_id: int, source: str, source_ids: Collection[int] | None
) -> tuple[list[Activity], int]:
    """Normalize the newest raw version of each activity. None means all activities.

    DISTINCT ON keeps the first row per source_id in the ORDER BY, which is
    the highest id, i.e. the version landed last. Returns (activities, rejected).
    """
    if source_ids is not None and not source_ids:
        return [], 0
    query = (
        select(RawActivityPayload.payload)
        .where(RawActivityPayload.athlete_id == athlete_id, RawActivityPayload.source == source)
        .order_by(RawActivityPayload.source_id, RawActivityPayload.id.desc())
        .ext(distinct_on(RawActivityPayload.source_id))
    )
    if source_ids is not None:
        query = query.where(RawActivityPayload.source_id.in_(source_ids))
    parse = PARSERS[source]
    activities: list[Activity] = []
    rejected = 0
    for payload in await session.scalars(query):
        try:
            activities.append(normalize_activity(parse(payload)))
        except (InvalidActivityError, KeyError, ValueError, TypeError):
            # The payload stays in raw; it just does not become an activity.
            rejected += 1
    return activities, rejected


async def _advance_cursor(
    session: AsyncSession,
    athlete_id: int,
    source: str,
    activities: Sequence[Activity],
    now: datetime,
) -> None:
    """Move the cursor forward to the newest start time, never backwards.

    GREATEST keeps the old value when an import only brought older
    activities, e.g. an edit to a run from last month.
    """
    if not activities:
        return
    newest = max(activity.started_at for activity in activities)
    statement = insert(IngestionCursor).values(
        athlete_id=athlete_id, source=source, high_watermark=newest, last_run_at=now
    )
    await session.execute(
        statement.on_conflict_do_update(
            index_elements=["athlete_id", "source"],
            set_={
                "high_watermark": func.greatest(
                    IngestionCursor.high_watermark, statement.excluded.high_watermark
                ),
                "last_run_at": statement.excluded.last_run_at,
            },
        )
    )
