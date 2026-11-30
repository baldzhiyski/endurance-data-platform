"""One set of tests, run against both repositories.

If the in-memory and the PostgreSQL repository pass the same tests, the app
behaves the same whichever one is plugged in. This is called a contract test.
The "sql" cases need PostgreSQL and are skipped without it.
"""

from dataclasses import replace

import pytest

from endurance.domain.training import Activity
from endurance.storage.repository import (
    ActivityRepository,
    InMemoryActivityRepository,
    SqlActivityRepository,
)

ATHLETE = 1
OTHER_ATHLETE = 2


@pytest.fixture(params=["memory", pytest.param("sql", marks=pytest.mark.integration)])
def repository(request: pytest.FixtureRequest) -> ActivityRepository:
    if request.param == "memory":
        return InMemoryActivityRepository()
    repo = SqlActivityRepository(request.getfixturevalue("session"))
    repo.ensure_athlete(ATHLETE, "Test athlete", "Europe/Berlin")
    repo.ensure_athlete(OTHER_ATHLETE, "Other athlete", "UTC")
    return repo


def test_saved_activities_come_back_oldest_first(repository, demo: list[Activity]):
    written = repository.save_activities(ATHLETE, "demo", reversed(demo))

    stored = repository.list_activities(ATHLETE)

    assert written == len(demo)
    assert list(stored) == sorted(demo, key=lambda a: (a.started_at, a.source_id))


def test_saving_again_updates_instead_of_duplicating(repository, demo: list[Activity]):
    repository.save_activities(ATHLETE, "demo", demo)
    edited = replace(demo[0], moving_seconds=demo[0].moving_seconds + 60)

    repository.save_activities(ATHLETE, "demo", [edited])

    assert len(repository.list_activities(ATHLETE)) == len(demo)
    assert repository.get_activity(ATHLETE, demo[0].source_id) == edited


def test_athletes_only_see_their_own_activities(repository, demo: list[Activity]):
    repository.save_activities(ATHLETE, "demo", demo)

    assert repository.list_activities(OTHER_ATHLETE) == []
    assert repository.get_activity(OTHER_ATHLETE, demo[0].source_id) is None


def test_unknown_activity_is_none(repository):
    assert repository.get_activity(ATHLETE, 999_999) is None


def test_saving_nothing_writes_nothing(repository):
    assert repository.save_activities(ATHLETE, "demo", []) == 0
    assert repository.list_activities(ATHLETE) == []
