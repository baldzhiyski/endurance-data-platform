"""Assemble the application: routers, error handlers and the built dashboard."""

import logging
from os import PathLike
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import APIRouter, FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.responses import Response

from endurance.api.errors import register_exception_handlers
from endurance.api.health import health_router
from endurance.api.report import report_router
from endurance.api.strava import strava_router
from endurance.config import get_settings

logger = logging.getLogger(__name__)

# backend/endurance/main.py -> parents[0] endurance, [1] backend, [2] repository root
DEFAULT_DASHBOARD_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist"

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(report_router)
api_router.include_router(strava_router)


class DashboardFiles(StaticFiles):
    """The built dashboard, with caching rules that survive new releases.

    Vite puts a content hash in every asset name (assets/index-D4hfZOu8.js),
    so an asset never changes once published: browsers may keep it for a year.
    index.html keeps its name and points at the current assets, so browsers
    must check it on every visit. Without this, a browser can keep running last
    week's dashboard against this week's API.
    """

    def file_response(self, full_path: PathLike[str] | str, *args: Any, **kwargs: Any) -> Response:
        response = super().file_response(full_path, *args, **kwargs)
        if "/assets/" in str(full_path).replace("\\", "/"):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            response.headers["Cache-Control"] = "no-cache"
        return response


def create_app(dashboard_dir: Path | None = None) -> FastAPI:
    """Create a FastAPI app with the API routes and, if built, the dashboard.

    The dashboard folder is, in order: the argument, ENDURANCE_DASHBOARD_DIR,
    then frontend/dist next to the code.
    """
    app = FastAPI(
        title="Endurance Data Platform",
        description="A backend for endurance athletes to track and analyze their training data.",
        version="0.2.0",
    )
    register_exception_handlers(app)

    # API first: the mount at "/" below matches every path.
    app.include_router(api_router)

    directory = dashboard_dir or get_settings().dashboard_dir or DEFAULT_DASHBOARD_DIR
    if directory.is_dir():
        app.mount("/", DashboardFiles(directory=directory, html=True), name="dashboard")
    else:
        logger.warning("No dashboard build at %s; serving the API only.", directory)

    return app


app = create_app()


if __name__ == "__main__":
    uvicorn.run(app, host="localhost", port=8000)
