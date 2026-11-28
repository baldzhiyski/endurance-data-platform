from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, HTTPException

from endurance.api.schemas import DemoReport, WeekOut
from endurance.domain.training import normalize_activity, summarize_weeks
from endurance.sources.demo import DEMO_ACTIVITIES

demo_router = APIRouter()


@demo_router.get("/api/demo/weeks")
def demo_weeks(timezone: str = "Europe/Berlin") -> DemoReport:
    """Return the synthetic activities grouped into weeks in the given timezone."""
    try:
        zone = ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise HTTPException(
            status_code=422, detail="Use an IANA timezone such as Europe/Berlin."
        ) from error

    normalized_activities = [normalize_activity(summary) for summary in DEMO_ACTIVITIES]
    weeks = summarize_weeks(normalized_activities, zone)

    return DemoReport(
        source="synthetic",
        timezone=timezone,
        weeks=[WeekOut.model_validate(week) for week in weeks],
    )
