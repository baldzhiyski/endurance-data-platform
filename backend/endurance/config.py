"""Application settings read from ENDURANCE_* environment variables or .env."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Everything that may differ between a laptop, CI and a container."""

    model_config = SettingsConfigDict(env_prefix="ENDURANCE_", env_file=".env", extra="ignore")

    default_timezone: str = "Europe/Berlin"
    dashboard_dir: Path | None = None  # None: the frontend/dist next to the code
    # None: no database, the demo season in memory. Example for compose.yaml's database:
    # postgresql+psycopg://endurance:endurance@127.0.0.1:5432/endurance?sslmode=disable
    database_url: str | None = None

    # Strava API application (slice 4). None until filled in backend/.env.
    strava_client_id: str | None = None
    # SecretStr prints as '**********', so the secret never lands in logs or
    # error messages. Read the real value with .get_secret_value().
    strava_client_secret: SecretStr | None = None
    strava_redirect_uri: str = "http://localhost:8000/api/strava/callback"
    # Key that encrypts stored Strava tokens. Create one with:
    #   uv run python -m endurance.cli generate-key
    token_encryption_key: SecretStr | None = None


@lru_cache
def get_settings() -> Settings:
    """One Settings per process. Tests replace it with app.dependency_overrides."""
    return Settings()
