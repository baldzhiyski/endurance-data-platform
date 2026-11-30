"""The connect flow end to end: our routes, a mocked Strava, the real test database."""

from collections.abc import AsyncIterator
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
import respx
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from endurance import main
from endurance.api import strava
from endurance.config import Settings, get_settings
from endurance.sources.strava import oauth
from endurance.storage.connections import StravaConnectionStore
from endurance.storage.crypto import TokenCipher
from endurance.storage.models import StravaConnectionRow

KEY = TokenCipher.generate_key()
FULL_SCOPE = "read,activity:read_all"


def strava_settings(database_url: str | None) -> Settings:
    return Settings(
        _env_file=None,
        strava_client_id="12345",
        strava_client_secret="secret",
        token_encryption_key=KEY,
        database_url=database_url,
    )


def test_status_without_configuration(tmp_path: Path):
    app = main.create_app(dashboard_dir=tmp_path / "no-build")
    app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None)

    assert TestClient(app).get("/api/strava/status").json() == {
        "configured": False,
        "connected": False,
        "strava_athlete_id": None,
        "scope": None,
    }


def test_connect_moves_the_browser_to_the_registered_address(tmp_path: Path):
    """Opened on 127.0.0.1, the sign-in restarts on localhost, where Strava returns."""
    app = main.create_app(dashboard_dir=tmp_path / "no-build")
    app.dependency_overrides[get_settings] = lambda: strava_settings("postgresql+psycopg://x/y")

    response = TestClient(app, base_url="http://127.0.0.1:8000").get(
        "/api/strava/connect", follow_redirects=False
    )

    assert response.status_code == 307
    assert response.headers["location"] == "http://localhost:8000/api/strava/connect"
    assert "set-cookie" not in response.headers


def test_connect_without_configuration_names_what_is_missing(tmp_path: Path):
    app = main.create_app(dashboard_dir=tmp_path / "no-build")
    app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None, strava_client_id="1")

    response = TestClient(app).get("/api/strava/connect", follow_redirects=False)

    assert response.status_code == 503
    assert "ENDURANCE_STRAVA_CLIENT_SECRET" in response.json()["detail"]


@pytest.fixture
async def client(
    tmp_path: Path, database_url: str, session: AsyncSession
) -> AsyncIterator[httpx.AsyncClient]:
    """The app, configured for Strava, writing into the rolled-back test session.

    An async client on the test's own event loop: the database session belongs
    to that loop, and asyncpg connections cannot be shared across loops.
    """
    app = main.create_app(dashboard_dir=tmp_path / "no-build")
    app.dependency_overrides[get_settings] = lambda: strava_settings(database_url)

    async def test_session() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[strava.database_session] = test_session
    transport = httpx.ASGITransport(app=app)
    # The same address as the redirect URI, as in a real sign-in.
    async with httpx.AsyncClient(
        transport=transport, base_url="http://localhost:8000"
    ) as test_client:
        yield test_client


async def start_sign_in(client: httpx.AsyncClient) -> str:
    response = await client.get("/api/strava/connect")
    assert response.status_code == 307
    return parse_qs(urlparse(response.headers["location"]).query)["state"][0]


@pytest.mark.integration
@pytest.mark.anyio
@respx.mock
async def test_successful_sign_in_stores_encrypted_tokens(client, session):
    respx.post(oauth.TOKEN_URL).respond(
        json={
            "access_token": "access-1",
            "refresh_token": "refresh-1",
            "expires_at": 1_796_000_000,
            "athlete": {"id": 777},
        }
    )
    state = await start_sign_in(client)

    response = await client.get(
        "/api/strava/callback", params={"state": state, "code": "code-1", "scope": FULL_SCOPE}
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/?strava=connected"
    row = (await session.scalars(select(StravaConnectionRow))).one()
    assert "refresh-1" not in row.refresh_token_encrypted
    tokens = await StravaConnectionStore(session, TokenCipher(KEY)).load(row.athlete_id)
    assert tokens is not None
    assert (tokens.strava_athlete_id, tokens.refresh_token) == (777, "refresh-1")


@pytest.mark.integration
@pytest.mark.anyio
async def test_a_callback_without_our_state_is_refused(client):
    await start_sign_in(client)

    response = await client.get(
        "/api/strava/callback", params={"state": "forged", "code": "code-1", "scope": FULL_SCOPE}
    )

    assert response.status_code == 400


@pytest.mark.integration
@pytest.mark.anyio
@pytest.mark.parametrize(
    ("params", "outcome"),
    [
        ({"error": "access_denied"}, "denied"),
        ({"code": "code-1", "scope": "read"}, "missing-scope"),
    ],
)
async def test_declined_sign_ins_return_to_the_dashboard(client, params, outcome):
    state = await start_sign_in(client)

    response = await client.get("/api/strava/callback", params={"state": state, **params})

    assert response.headers["location"] == f"/?strava={outcome}"
