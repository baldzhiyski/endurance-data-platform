"""Spec for exercise 1: serve the built dashboard from the same app as the API.

Each test builds its own app with a temporary "dist" folder, so the tests never
depend on whether you ran `npm run build`. That is the point of an app factory.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from endurance import main


@pytest.fixture
def build_dir(tmp_path: Path) -> Path:
    """A fake Vite build: index.html plus one hashed asset."""
    (tmp_path / "index.html").write_text(
        "<!doctype html><title>Training review</title>", encoding="utf-8"
    )
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "index-abc123.js").write_text("console.log('ok');", encoding="utf-8")
    return tmp_path


def make_client(dashboard_dir: Path) -> TestClient:
    if not hasattr(main, "create_app"):
        pytest.fail(
            "Exercise 1: add create_app(dashboard_dir) to main.py. See the TODO(me) there.",
            pytrace=False,
        )
    return TestClient(main.create_app(dashboard_dir=dashboard_dir))


def test_root_serves_the_built_index(build_dir: Path) -> None:
    response = make_client(build_dir).get("/")

    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/html")
    assert "<title>Training review</title>" in response.text


def test_built_assets_are_served(build_dir: Path) -> None:
    response = make_client(build_dir).get("/assets/index-abc123.js")

    assert response.status_code == 200, response.text
    assert "javascript" in response.headers["content-type"]


def test_api_routes_still_win_when_the_dashboard_is_mounted(build_dir: Path) -> None:
    client = make_client(build_dir)

    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/report").json()["source"] == "demo"


def test_api_works_without_a_dashboard_build(tmp_path: Path) -> None:
    client = make_client(tmp_path / "missing-dist")

    assert client.get("/api/health").status_code == 200


def test_index_is_revalidated_and_hashed_assets_are_cached_for_good(build_dir: Path) -> None:
    client = make_client(build_dir)

    assert client.get("/").headers["cache-control"] == "no-cache"
    asset = client.get("/assets/index-abc123.js").headers["cache-control"]
    assert asset == "public, max-age=31536000, immutable"
