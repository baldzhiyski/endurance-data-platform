"""Turn domain exceptions into HTTP responses, in one place.

Routes do not catch domain errors themselves. If any route lets an
InvalidActivityError escape, the client gets:
    422 {"detail": "Negative moving_time is not allowed: -1"}
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from endurance.domain.errors import InvalidActivityError


async def _invalid_activity(request: Request, error: Exception) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(error)})


def register_exception_handlers(app: FastAPI) -> None:
    """Attach all domain-error handlers. create_app calls this once."""
    app.add_exception_handler(InvalidActivityError, _invalid_activity)
