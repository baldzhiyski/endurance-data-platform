"""Application settings read from ENDURANCE_* environment variables or .env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Everything that may differ between a laptop, CI and a container."""

    model_config = SettingsConfigDict(env_prefix="ENDURANCE_", env_file=".env", extra="ignore")

    default_timezone: str = "Europe/Berlin"
    dashboard_dir: Path | None = None  # None: the frontend/dist next to the code


@lru_cache
def get_settings() -> Settings:
    """One Settings per process. Tests replace it with app.dependency_overrides."""
    return Settings()
