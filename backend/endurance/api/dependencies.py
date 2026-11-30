"""FastAPI dependencies that several routes share.

A dependency is a function FastAPI calls before the route, passing its result
in as a parameter. Routes declare what they need; FastAPI builds it.
"""

from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import Depends, HTTPException, Query

from endurance.config import Settings, get_settings
from endurance.domain.training import Activity
from endurance.sources.season import load_season_activities

# Route parameter type that receives the application settings.
SettingsDep = Annotated[Settings, Depends(get_settings)]


def reporting_timezone(
    settings: SettingsDep,
    timezone: Annotated[str | None, Query(description="IANA name, e.g. Europe/Berlin")] = None,
) -> ZoneInfo:
    """Return the timezone the report should use.

    Uses the ?timezone= query parameter when given, otherwise the configured
    default (ENDURANCE_DEFAULT_TIMEZONE, Europe/Berlin unless changed).
        /api/demo/report                   -> Europe/Berlin
        /api/demo/report?timezone=UTC      -> UTC
        /api/demo/report?timezone=Mars/Base -> 422 response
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


def demo_activities() -> tuple[Activity, ...]:
    """The activities the demo routes report on: the generated 26-week season.

    Tests replace this with the ten hand-checked fixtures through
    app.dependency_overrides, so their expected numbers stay small.
    """
    return load_season_activities()


# Route parameter type that receives the activities to report on.
DemoActivities = Annotated[tuple[Activity, ...], Depends(demo_activities)]
