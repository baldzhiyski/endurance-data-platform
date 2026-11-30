"""Spec for slice 2, task 2.9: settings from the environment (pydantic-settings).

endurance/config.py
    Settings(BaseSettings), env prefix ENDURANCE_, reads .env
        default_timezone: str = "Europe/Berlin"
        dashboard_dir: Path | None = None       None means frontend/dist
    get_settings() -> Settings                   cached; routes get it via Depends
The report endpoint uses settings.default_timezone when ?timezone= is absent.
create_app() without dashboard_dir uses settings.dashboard_dir.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from endurance import config, main


@pytest.fixture(autouse=True)
def fresh_settings(monkeypatch):
    """Tests must not see your real .env or an earlier cached Settings."""
    monkeypatch.delenv("ENDURANCE_DEFAULT_TIMEZONE", raising=False)
    monkeypatch.delenv("ENDURANCE_DASHBOARD_DIR", raising=False)
    if hasattr(config, "get_settings"):
        config.get_settings.cache_clear()
    yield
    if hasattr(config, "get_settings"):
        config.get_settings.cache_clear()


def test_defaults():
    settings = config.Settings(_env_file=None)

    assert settings.default_timezone == "Europe/Berlin"
    assert settings.dashboard_dir is None


def test_environment_variables_override_defaults(monkeypatch):
    monkeypatch.setenv("ENDURANCE_DEFAULT_TIMEZONE", "America/New_York")

    assert config.Settings(_env_file=None).default_timezone == "America/New_York"


def test_report_uses_the_configured_timezone(tmp_path: Path):
    app = main.create_app(dashboard_dir=tmp_path / "no-build")
    app.dependency_overrides[config.get_settings] = lambda: config.Settings(
        _env_file=None, default_timezone="UTC"
    )

    report = TestClient(app).get("/api/demo/report").json()

    assert report["timezone"] == "UTC"


def test_dashboard_dir_from_environment(monkeypatch, tmp_path: Path):
    (tmp_path / "index.html").write_text("<title>From env</title>", encoding="utf-8")
    monkeypatch.setenv("ENDURANCE_DASHBOARD_DIR", str(tmp_path))

    response = TestClient(main.create_app()).get("/")

    assert "<title>From env</title>" in response.text


def test_strava_secret_never_prints(monkeypatch):
    monkeypatch.setenv("ENDURANCE_STRAVA_CLIENT_SECRET", "abc123")

    settings = config.Settings(_env_file=None)

    assert settings.strava_client_secret is not None
    assert settings.strava_client_secret.get_secret_value() == "abc123"
    assert "abc123" not in repr(settings)
