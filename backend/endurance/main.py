import logging
from pathlib import Path
from endurance.api.health import health_router
from endurance.api.demo import demo_router
import uvicorn
from fastapi import APIRouter, FastAPI
from fastapi.staticfiles import StaticFiles

logger = logging.getLogger(__name__)

# backend/endurance/main.py -> parents[0] endurance, [1] backend, [2] repository root
DEFAULT_DASHBOARD_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist"


def create_app(dashboard_dir: Path | None = None) -> FastAPI:
    """Create a FastAPI app with the API routes and, if built, the dashboard."""
    app = FastAPI(
        title="Endurance Data Platform",
        description="A backend for endurance athletes to track and analyze their training data.",
        version="0.1.0",
    )

    app.include_router(api_router)

    directory = dashboard_dir if dashboard_dir is not None else DEFAULT_DASHBOARD_DIR
    if directory.is_dir():
        app.mount("/", StaticFiles(directory=directory, html=True), name="dashboard")
    else:
        logger.warning("No dashboard build at %s; serving the API only.", directory)

    return app

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(demo_router)

app = create_app()


if __name__ == "__main__":
    uvicorn.run(app, host="localhost", port=8000)
