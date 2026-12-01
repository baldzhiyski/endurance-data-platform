"""Landing payloads in raw and building activities from them.

The first tests need no database. The rest run against the test database
(see tests/conftest.py) and are skipped without it.
"""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from endurance.domain.reports import summarize_periods
from endurance.pipeline.ingest import (
    OVERLAP,
    forget,
    ingest,
    payload_hash,
    read_cursor,
    rebuild,
    window_start,
)
from endurance.sources.season import generate_season
from endurance.storage.models import ActivityRow, RawActivityPayload
from endurance.storage.repository import SqlActivityRepository

ATHLETE = 1
NOW = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)
BERLIN = ZoneInfo("Europe/Berlin")


def strava_run(item_id: int, start: str = "2026-11-20T07:00:00Z", **extra: object) -> dict:
    return {
        "id": item_id,
        "sport_type": "Run",
        "start_date": start,
        "moving_time": 3600,
        "distance": 10000.0,
        **extra,
    }


# No database --------------------------------------------------------------------


def test_the_hash_ignores_key_order_but_not_values():
    assert payload_hash({"id": 1, "distance": 10.0}) == payload_hash({"distance": 10.0, "id": 1})
    assert payload_hash({"id": 1, "distance": 10.0}) != payload_hash({"id": 1, "distance": 10.5})


def test_the_first_import_reads_the_backfill_window():
    assert window_start(None, NOW, backfill_days=180) == NOW - timedelta(days=180)


def test_later_imports_start_shortly_before_the_cursor():
    cursor = datetime(2026, 11, 28, 6, 31, tzinfo=UTC)

    assert window_start(cursor, NOW, backfill_days=180) == cursor - OVERLAP


# With PostgreSQL ------------------------------------------------------------------


@pytest.fixture
async def athlete(session: AsyncSession) -> int:
    await SqlActivityRepository(session).ensure_athlete(ATHLETE, "Test athlete", "Europe/Berlin")
    return ATHLETE


async def count(session: AsyncSession, table: type) -> int:
    return await session.scalar(select(func.count()).select_from(table)) or 0


@pytest.mark.integration
@pytest.mark.anyio
async def test_the_same_payloads_twice_land_once(session, athlete):
    payloads = [strava_run(1), strava_run(2)]

    first = await ingest(session, athlete, "strava", payloads, NOW)
    second = await ingest(session, athlete, "strava", payloads, NOW)

    assert (first.landed, first.unchanged, first.saved) == (2, 0, 2)
    assert (second.landed, second.unchanged, second.saved) == (0, 2, 0)
    assert await count(session, RawActivityPayload) == 2
    assert await count(session, ActivityRow) == 2


@pytest.mark.integration
@pytest.mark.anyio
async def test_an_edit_lands_as_a_new_version_and_updates_the_activity(session, athlete):
    await ingest(session, athlete, "strava", [strava_run(1, moving_time=3600)], NOW)

    # Later the athlete trims the recording at Strava: same activity, new data.
    result = await ingest(session, athlete, "strava", [strava_run(1, moving_time=3300)], NOW)

    assert (result.landed, result.saved) == (1, 1)
    versions = await session.scalars(
        select(RawActivityPayload.payload["moving_time"].as_integer()).order_by(
            RawActivityPayload.id
        )
    )
    assert list(versions) == [3600, 3300]  # both kept in raw, oldest first
    stored = await SqlActivityRepository(session).get_activity(athlete, "strava", 1)
    assert stored is not None and stored.moving_seconds == 3300  # the newest wins


@pytest.mark.integration
@pytest.mark.anyio
async def test_raw_rows_cannot_be_changed(session, athlete):
    await ingest(session, athlete, "strava", [strava_run(1)], NOW)

    with pytest.raises(DBAPIError, match="append-only"):
        await session.execute(update(RawActivityPayload).values(payload={"id": 1}))


@pytest.mark.integration
@pytest.mark.anyio
async def test_bad_data_stays_in_raw_but_does_not_become_an_activity(session, athlete):
    result = await ingest(
        session, athlete, "strava", [strava_run(1), strava_run(2, moving_time=-5)], NOW
    )

    assert (result.landed, result.saved, result.rejected) == (2, 1, 1)
    assert await count(session, RawActivityPayload) == 2
    assert await count(session, ActivityRow) == 1


@pytest.mark.integration
@pytest.mark.anyio
async def test_the_cursor_follows_the_newest_activity_and_never_moves_back(session, athlete):
    assert await read_cursor(session, athlete, "strava") is None

    await ingest(session, athlete, "strava", [strava_run(1, "2026-11-28T06:31:00Z")], NOW)
    # An edit to an older activity arrives later.
    await ingest(session, athlete, "strava", [strava_run(2, "2026-10-02T07:00:00Z")], NOW)

    assert await read_cursor(session, athlete, "strava") == datetime(
        2026, 11, 28, 6, 31, tzinfo=UTC
    )


@pytest.mark.integration
@pytest.mark.anyio
async def test_the_activities_can_be_rebuilt_from_raw_with_identical_reports(session, athlete):
    await ingest(session, athlete, "demo", generate_season(), NOW)
    repository = SqlActivityRepository(session)
    before = summarize_periods(await repository.list_activities(athlete, "demo"), BERLIN, "week")

    # Lose the whole activities table, then rebuild it from raw.
    await session.execute(text("delete from activities"))
    result = await rebuild(session, athlete, "demo")

    after = summarize_periods(await repository.list_activities(athlete, "demo"), BERLIN, "week")
    assert result.saved == len(generate_season())
    assert after == before


@pytest.mark.integration
@pytest.mark.anyio
async def test_forget_removes_one_source_from_every_layer(session, athlete):
    await ingest(session, athlete, "strava", [strava_run(1)], NOW)
    await ingest(session, athlete, "demo", generate_season()[:3], NOW)

    await forget(session, athlete, "strava")

    assert await read_cursor(session, athlete, "strava") is None
    sources = await session.scalars(select(RawActivityPayload.source).distinct())
    assert list(sources) == ["demo"]
    assert await count(session, ActivityRow) == 3
