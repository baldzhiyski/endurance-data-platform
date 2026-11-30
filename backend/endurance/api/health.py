from fastapi import APIRouter

health_router = APIRouter()


@health_router.get("/api/health", status_code=200)
def health() -> dict[str, str]:
    """Return a simple health check response."""
    return {"status": "ok"}
