"""API tests run against the ten hand-checked fixtures, not the season or a database."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from endurance import main
from endurance.api.dependencies import DEMO_ATHLETE_ID, activity_repository
from endurance.sources.demo import load_demo_activities
from endurance.storage.repository import InMemoryActivityRepository


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    repository = InMemoryActivityRepository()
    repository.save_activities(DEMO_ATHLETE_ID, "demo", load_demo_activities())
    app = main.create_app(dashboard_dir=tmp_path / "no-build")
    app.dependency_overrides[activity_repository] = lambda: repository
    yield TestClient(app)
