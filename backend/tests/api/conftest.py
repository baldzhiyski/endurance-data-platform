"""API tests run against the ten hand-checked fixtures, not the generated season."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from endurance import main
from endurance.api.dependencies import demo_activities
from endurance.sources.demo import load_demo_activities


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    app = main.create_app(dashboard_dir=tmp_path / "no-build")
    app.dependency_overrides[demo_activities] = lambda: tuple(load_demo_activities())
    yield TestClient(app)
