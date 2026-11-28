from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import uvicorn
from fastapi import FastAPI, HTTPException

from endurance.sources.demo import DEMO_ACTIVITIES
from endurance.domain.training import normalize_activity, summarize_weeks

app = FastAPI(
    title="Endurance Data Platform",
    description="A backend for endurance athletes to track and analyze their training data.",
    version="0.1.0",
)


@app.get("/api/health", status_code=200)
def health() -> dict[str, str]:
    """Return a simple health check response."""
    return {"status": "ok"}


@app.get("/api/demo/weeks", status_code=200)
def demo_weeks(timezone: str = "Europe/Berlin") -> dict[
    str, str | list[dict[str, str | dict[str, int] | list[dict[str, str | int | float | None]]]]
]:
    """Return a synthetic training week summary for the demo."""
    try:
        zone = ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise HTTPException(status_code=422, detail="Use an IANA timezone such as Europe/Berlin.") from error

    normalized_activities = [normalize_activity(summary) for summary in DEMO_ACTIVITIES]
    weeks = summarize_weeks(normalized_activities, zone)

    return {
        "source": "synthetic",
        "timezone": timezone,
        "weeks": [
            {
                "week_start": week["week_start"].isoformat(),
                "seconds_by_sport": week["seconds_by_sport"],
                "activities": [
                    {
                        "source_id": activity.source_id,
                        "sport": activity.sport,
                        "started_at": activity.started_at.isoformat(),
                        "moving_seconds": activity.moving_seconds,
                        "average_speed": activity.average_speed_meters_per_second,
                        "average_heart_rate": activity.average_heart_rate_bpm,
                        "maximum_heart_rate": activity.maximum_heart_rate_bpm,
                        "minimum_heart_rate": activity.minimum_heart_rate_bpm,
                        "distance_meters": activity.distance_meters,
                        "elevation_gain": activity.elevation_gain,
                        "elevation_loss": activity.elevation_loss,
                    }
                    for activity in week["activities"]
                ],
            }
            for week in weeks
        ],
    }


# TODO(me) Exercise 1: app factory + dashboard mount. Spec: tests/api/test_dashboard.py
#
# Contract:
#   create_app(dashboard_dir: Path | None = None) -> FastAPI
#   - builds a fresh FastAPI app, registers the API routes, then mounts the
#     dashboard folder at "/" so index.html and /assets/... are served
#   - None means "the real build": frontend/dist, located relative to THIS file
#     (hint: Path(__file__).resolve().parents[...]); never rely on the cwd
#   - a missing folder must not crash startup: the API still works
#   Keep a module-level `app = create_app()` so `uvicorn endurance.main:app` works.
#
# Hints, in order:
#   1. Your routes use the @app decorator, which needs `app` to exist at import
#      time. Inside a factory there is no global app yet. Look at
#      app.add_api_route(...) or, better, fastapi.APIRouter + app.include_router.
#   2. fastapi.staticfiles.StaticFiles(directory=..., html=True). What does
#      html=True change? What does it do when the directory does not exist?
#   3. Order matters: a mount at "/" matches every path. Register it last.
#   4. When the mount works, delete the placeholder route below.
# Predict before running: which of the 4 dashboard tests pass with a correct
# mount but no missing-folder check?
@app.get("/", status_code=200)
def serve_dashboard() -> dict[str, str]:
    """Serve the built dashboard if it exists, otherwise return a placeholder."""
    return {"message": "Dashboard not built yet. Please build the frontend."}


if __name__ == "__main__":
    uvicorn.run(app, host="localhost", port=8000)

