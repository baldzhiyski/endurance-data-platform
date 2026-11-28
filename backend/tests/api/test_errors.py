"""Spec for slice 2, task 2.8: domain exceptions, mapped to HTTP in one place.

endurance/domain/errors.py
    InvalidActivityError(ValueError)   raised by normalize_activity for bad input
create_app registers one exception handler: InvalidActivityError -> 422 with
{"detail": str(error)}. Routes do not catch it themselves.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from endurance import main
from endurance.domain import errors
from endurance.domain.training import normalize_activity


def test_invalid_activity_error_is_a_value_error():
    assert issubclass(errors.InvalidActivityError, ValueError)


def test_normalization_raises_the_domain_error():
    summary = {
        "id": 1,
        "sport_type": "Run",
        "start_date": "2026-10-25T13:00:00Z",
        "moving_time": -1,
    }

    with pytest.raises(errors.InvalidActivityError):
        normalize_activity(summary)


def test_domain_error_becomes_422_without_a_try_in_the_route(tmp_path: Path):
    app = main.create_app(dashboard_dir=tmp_path / "no-build")

    def broken() -> None:
        raise errors.InvalidActivityError("Negative moving_time is not allowed: -1")

    app.add_api_route("/api/test/broken", broken)
    response = TestClient(app).get("/api/test/broken")

    assert response.status_code == 422
    assert response.json() == {"detail": "Negative moving_time is not allowed: -1"}
