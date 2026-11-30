"""Where activities are kept: one interface, two implementations.

ActivityRepository is a Protocol, Python's version of a Java interface that
classes satisfy by having the right methods, without inheriting from it.
Routes depend only on the Protocol, so the same code runs on:

    InMemoryActivityRepository   the demo season or test fixtures, no database
    SqlActivityRepository        PostgreSQL through async SQLAlchemy

The methods are `async`: reading from PostgreSQL means waiting for the
network, and while one request waits the server can work on others.
Example:
    await repository.save_activities(athlete_id=1, source="demo", activities=season)
        -> 154, the number written
    await repository.list_activities(athlete_id=1, source="demo")                -> 154 activities
    await repository.get_activity(athlete_id=1, source="demo", source_id=1042)   -> one, or None
"""

from collections.abc import Iterable, Sequence
from typing import Protocol

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from endurance.domain.training import Activity
from endurance.storage.mapping import to_domain, to_row
from endurance.storage.models import ActivityRow, AthleteRow


class ActivityRepository(Protocol):
    async def list_activities(self, athlete_id: int, source: str) -> Sequence[Activity]:
        """An athlete's activities from one source ("demo" or "strava"), oldest first."""
        ...

    async def get_activity(self, athlete_id: int, source: str, source_id: int) -> Activity | None:
        """One activity by the provider's id, or None if the athlete has no such activity."""
        ...

    async def save_activities(
        self, athlete_id: int, source: str, activities: Iterable[Activity]
    ) -> int:
        """Insert new activities and update ones already stored. Returns how many were written.

        Saving the same activities twice leaves one copy of each, so a re-sync
        from Strava is always safe to repeat.
        """
        ...

    async def delete_activities(self, athlete_id: int, source: str) -> int:
        """Remove all of an athlete's activities from one source. Returns how many went.

        Used when an athlete disconnects Strava: their Strava data goes with it.
        """
        ...


class InMemoryActivityRepository:
    """Activities in a dictionary. Used for the demo season and for tests."""

    def __init__(self) -> None:
        # athlete id -> (source, source id) -> activity
        self._activities: dict[int, dict[tuple[str, int], Activity]] = {}

    @classmethod
    def with_activities(
        cls, athlete_id: int, source: str, activities: Iterable[Activity]
    ) -> "InMemoryActivityRepository":
        """A repository already holding some activities, built without awaiting.

        InMemoryActivityRepository.with_activities(1, "demo", fixtures)
        """
        repository = cls()
        repository._store(athlete_id, source, activities)
        return repository

    async def list_activities(self, athlete_id: int, source: str) -> Sequence[Activity]:
        stored = self._activities.get(athlete_id, {})
        chosen = [activity for (kind, _), activity in stored.items() if kind == source]
        return sorted(chosen, key=lambda a: (a.started_at, a.source_id))

    async def get_activity(self, athlete_id: int, source: str, source_id: int) -> Activity | None:
        return self._activities.get(athlete_id, {}).get((source, source_id))

    async def save_activities(
        self, athlete_id: int, source: str, activities: Iterable[Activity]
    ) -> int:
        return self._store(athlete_id, source, activities)

    async def delete_activities(self, athlete_id: int, source: str) -> int:
        stored = self._activities.get(athlete_id, {})
        doomed = [key for key in stored if key[0] == source]
        for key in doomed:
            del stored[key]
        return len(doomed)

    def _store(self, athlete_id: int, source: str, activities: Iterable[Activity]) -> int:
        stored = self._activities.setdefault(athlete_id, {})
        count = 0
        for activity in activities:
            stored[(source, activity.source_id)] = activity
            count += 1
        return count


class SqlActivityRepository:
    """Activities in PostgreSQL. The caller owns the session and commits it."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_activities(self, athlete_id: int, source: str) -> Sequence[Activity]:
        query = (
            select(ActivityRow)
            .where(ActivityRow.athlete_id == athlete_id, ActivityRow.source == source)
            .order_by(ActivityRow.started_at, ActivityRow.source_id)
        )
        return [to_domain(row) for row in await self._session.scalars(query)]

    async def get_activity(self, athlete_id: int, source: str, source_id: int) -> Activity | None:
        query = select(ActivityRow).where(
            ActivityRow.athlete_id == athlete_id,
            ActivityRow.source == source,
            ActivityRow.source_id == source_id,
        )
        row = (await self._session.scalars(query)).first()
        return None if row is None else to_domain(row)

    async def save_activities(
        self, athlete_id: int, source: str, activities: Iterable[Activity]
    ) -> int:
        rows = [_columns(to_row(a, athlete_id, source)) for a in activities]
        if not rows:
            return 0
        # One INSERT ... ON CONFLICT DO UPDATE ("upsert") for all rows: new
        # activities are added, known ones get the latest values.
        statement = insert(ActivityRow).values(rows)
        updatable = {
            name: statement.excluded[name]
            for name in rows[0]
            if name not in ("athlete_id", "source", "source_id")
        }
        await self._session.execute(
            statement.on_conflict_do_update(constraint="uq_activity_source", set_=updatable)
        )
        return len(rows)

    async def delete_activities(self, athlete_id: int, source: str) -> int:
        result = await self._session.execute(
            delete(ActivityRow).where(
                ActivityRow.athlete_id == athlete_id, ActivityRow.source == source
            )
        )
        return result.rowcount or 0  # type: ignore[attr-defined]

    async def ensure_athlete(self, athlete_id: int, name: str, timezone: str) -> None:
        """Create the athlete if missing. Activities need an athlete to belong to."""
        if await self._session.get(AthleteRow, athlete_id) is None:
            self._session.add(AthleteRow(id=athlete_id, name=name, timezone=timezone))
            await self._session.flush()


def _columns(row: ActivityRow) -> dict[str, object]:
    """The column values of an unsaved row, as a dict for a bulk INSERT."""
    return {
        column.key: getattr(row, column.key)
        for column in ActivityRow.__table__.columns
        if column.key != "id"
    }
