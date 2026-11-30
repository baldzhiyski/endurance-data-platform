"""One set of tests, run against both repositories.

If the in-memory and the PostgreSQL repository pass the same tests, the app
behaves the same whichever one is plugged in. This is called a contract test.
The "sql" cases need PostgreSQL and are skipped without it.
"""

from dataclasses import replace

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from endurance.domain.training import Activity
from endurance.storage.repository import (
    ActivityRepository,
    InMemoryActivityRepository,
    SqlActivityRepository,
)

# Run every test (and async fixture) in this module on asyncio.
pytestmark = pytest.mark.anyio

ATHLETE = 1
OTHER_ATHLETE = 2


@pytest.fixture
async def memory_repository() -> ActivityRepository:
    return InMemoryActivityRepository()


@pytest.fixture
async def sql_repository(session: AsyncSession) -> ActivityRepository:
    repo = SqlActivityRepository(session)
    await repo.ensure_athlete(ATHLETE, "Test athlete", "Europe/Berlin")
    await repo.ensure_athlete(OTHER_ATHLETE, "Other athlete", "UTC")
    return repo


@pytest.fixture(params=["memory", pytest.param("sql", marks=pytest.mark.integration)])
def repository(request: pytest.FixtureRequest) -> ActivityRepository:
    """Each test runs once per repository. A plain def: it only picks the fixture by name."""
    repo: ActivityRepository = request.getfixturevalue(f"{request.param}_repository")
    return repo


async def test_saved_activities_come_back_oldest_first(repository, demo: list[Activity]):
    written = await repository.save_activities(ATHLETE, "demo", reversed(demo))

    stored = await repository.list_activities(ATHLETE, "demo")

    assert written == len(demo)
    assert list(stored) == sorted(demo, key=lambda a: (a.started_at, a.source_id))


async def test_saving_again_updates_instead_of_duplicating(repository, demo: list[Activity]):
    await repository.save_activities(ATHLETE, "demo", demo)
    edited = replace(demo[0], moving_seconds=demo[0].moving_seconds + 60)

    await repository.save_activities(ATHLETE, "demo", [edited])

    assert len(await repository.list_activities(ATHLETE, "demo")) == len(demo)
    assert await repository.get_activity(ATHLETE, "demo", demo[0].source_id) == edited


async def test_athletes_only_see_their_own_activities(repository, demo: list[Activity]):
    await repository.save_activities(ATHLETE, "demo", demo)

    assert await repository.list_activities(OTHER_ATHLETE, "demo") == []
    assert await repository.get_activity(OTHER_ATHLETE, "demo", demo[0].source_id) is None


async def test_unknown_activity_is_none(repository):
    assert await repository.get_activity(ATHLETE, "demo", 999_999) is None


async def test_saving_nothing_writes_nothing(repository):
    assert await repository.save_activities(ATHLETE, "demo", []) == 0
    assert await repository.list_activities(ATHLETE, "demo") == []


async def test_sources_stay_apart(repository, demo: list[Activity]):
    """Demo data and Strava data of the same athlete never mix in one report."""
    await repository.save_activities(ATHLETE, "demo", demo[:3])
    await repository.save_activities(ATHLETE, "strava", demo[3:5])

    assert len(await repository.list_activities(ATHLETE, "demo")) == 3
    assert len(await repository.list_activities(ATHLETE, "strava")) == 2
    assert await repository.get_activity(ATHLETE, "strava", demo[0].source_id) is None


async def test_deleting_one_source_keeps_the_other(repository, demo: list[Activity]):
    await repository.save_activities(ATHLETE, "demo", demo[:3])
    await repository.save_activities(ATHLETE, "strava", demo[3:5])

    assert await repository.delete_activities(ATHLETE, "strava") == 2
    assert await repository.list_activities(ATHLETE, "strava") == []
    assert len(await repository.list_activities(ATHLETE, "demo")) == 3
