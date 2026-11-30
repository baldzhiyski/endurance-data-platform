"""FastAPI dependencies that several routes share.

A dependency is a function FastAPI calls before the route, passing its result
in as a parameter. Routes declare what they need; FastAPI builds it.
"""

from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import Depends, HTTPException, Query

from endurance.config import Settings, get_settings
from endurance.domain.training import Activity
from endurance.sources.season import load_season_activities
from endurance.storage.database import session_scope
from endurance.storage.repository import (
    ActivityRepository,
    InMemoryActivityRepository,
    SqlActivityRepository,
)

# Route parameter type that receives the application settings.
SettingsDep = Annotated[Settings, Depends(get_settings)]


def reporting_timezone(
    settings: SettingsDep,
    timezone: Annotated[str | None, Query(description="IANA name, e.g. Europe/Berlin")] = None,
) -> ZoneInfo:
    """Return the timezone the report should use.

    Uses the ?timezone= query parameter when given, otherwise the configured
    default (ENDURANCE_DEFAULT_TIMEZONE, Europe/Berlin unless changed).
        /api/report                   -> Europe/Berlin
        /api/report?timezone=UTC      -> UTC
        /api/report?timezone=Mars/Base -> 422 response
    """
    name = timezone or settings.default_timezone
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as error:
        # ValueError covers malformed names such as "../UTC".
        raise HTTPException(
            status_code=422, detail="Use an IANA timezone such as Europe/Berlin."
        ) from error


# Route parameter type that receives the validated ZoneInfo.
ReportingTimezone = Annotated[ZoneInfo, Depends(reporting_timezone)]


# This local app has one athlete until accounts arrive in slice 6.
DEMO_ATHLETE_ID = 1

# Where a report's activities come from: the generated season, or Strava.
Source = Literal["demo", "strava"]


@lru_cache
def _season_repository() -> InMemoryActivityRepository:
    """The generated season in memory, built once per process."""
    return InMemoryActivityRepository.with_activities(
        DEMO_ATHLETE_ID, "demo", load_season_activities()
    )


async def activity_repository(settings: SettingsDep) -> AsyncIterator[ActivityRepository]:
    """Where the routes read activities from.

    With ENDURANCE_DATABASE_URL set: PostgreSQL, one session per request,
    committed when the request succeeds. Without it: the demo season in memory.
    Tests replace this dependency with a repository holding their fixtures.
    """
    if settings.database_url is None:
        yield _season_repository()
        return
    async for session in session_scope(settings.database_url):
        yield SqlActivityRepository(session)


Repository = Annotated[ActivityRepository, Depends(activity_repository)]


async def report_activities(
    repository: Repository,
    source: Annotated[
        Source, Query(description="demo: the generated season, strava: synced")
    ] = "demo",
) -> tuple[Activity, ...]:
    """The athlete's activities from one source, from whichever repository is active.

    Async because loading means waiting for the database. The routes that use
    the result stay plain `def`: FastAPI runs those in a thread pool, so their
    CPU-heavy report calculations never block the event loop.
    """
    return tuple(await repository.list_activities(DEMO_ATHLETE_ID, source))


# Route parameter type that receives the activities to report on.
ReportActivities = Annotated[tuple[Activity, ...], Depends(report_activities)]
