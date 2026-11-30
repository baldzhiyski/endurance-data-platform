"""Sign-in and activity reads against a mocked Strava (respx). No real network calls."""

from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
import respx

from endurance.sources.strava import oauth
from endurance.sources.strava.client import API_URL, StravaClient
from endurance.sources.strava.http import new_http_client

pytestmark = pytest.mark.anyio

TOKEN_RESPONSE = {
    "token_type": "Bearer",
    "access_token": "access-1",
    "refresh_token": "refresh-1",
    "expires_at": 1_796_000_000,
    "athlete": {"id": 777, "firstname": "Test"},
}


def test_authorize_url_asks_for_activity_access_and_carries_the_state():
    url = oauth.authorize_url("12345", "http://localhost:8000/api/strava/callback", "s-1")

    query = parse_qs(urlparse(url).query)
    assert url.startswith(oauth.AUTHORIZE_URL)
    assert query["client_id"] == ["12345"]
    assert query["response_type"] == ["code"]
    assert query["scope"] == ["read,activity:read_all"]
    assert query["state"] == ["s-1"]


@pytest.mark.parametrize(
    ("scope", "granted"),
    [("read,activity:read_all", True), ("read,activity:read", True), ("read", False), ("", False)],
)
def test_activity_access_check(scope, granted):
    assert oauth.granted_activity_access(scope) is granted


def test_tokens_refresh_five_minutes_before_they_expire():
    expires = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
    tokens = oauth.StravaTokens(1, "a", "r", expires, "read")

    assert tokens.needs_refresh(expires - timedelta(minutes=4))
    assert not tokens.needs_refresh(expires - timedelta(minutes=10))


@respx.mock
async def test_exchanging_the_code_returns_tokens():
    route = respx.post(oauth.TOKEN_URL).respond(json=TOKEN_RESPONSE)

    async with new_http_client() as http:
        tokens = await oauth.exchange_code(
            http, "12345", "secret", "code-1", "read,activity:read_all"
        )

    sent = parse_qs(route.calls.last.request.content.decode())
    assert sent["grant_type"] == ["authorization_code"]
    assert sent["code"] == ["code-1"]
    assert (tokens.strava_athlete_id, tokens.access_token, tokens.refresh_token) == (
        777,
        "access-1",
        "refresh-1",
    )
    assert tokens.expires_at == datetime.fromtimestamp(1_796_000_000, UTC)


@respx.mock
async def test_refresh_keeps_the_athlete_and_takes_the_rotated_refresh_token():
    respx.post(oauth.TOKEN_URL).respond(
        json={**TOKEN_RESPONSE, "access_token": "access-2", "refresh_token": "refresh-2"}
    )
    old = oauth.StravaTokens(777, "access-1", "refresh-1", datetime.now(UTC), "read")

    async with new_http_client() as http:
        new = await oauth.refresh(http, "12345", "secret", old)

    assert (new.strava_athlete_id, new.access_token, new.refresh_token) == (
        777,
        "access-2",
        "refresh-2",
    )


@respx.mock
async def test_a_rejected_code_raises_a_clear_error():
    respx.post(oauth.TOKEN_URL).respond(400, json={"message": "Bad Request"})

    async with new_http_client() as http:
        with pytest.raises(oauth.StravaAuthError):
            await oauth.exchange_code(http, "12345", "secret", "used-code", "read")


@respx.mock
async def test_client_reads_every_page_of_the_window():
    def activity(n: int) -> dict:
        return {"id": n, "start_date": f"2026-10-{n % 28 + 1:02d}T07:00:00Z"}

    pages = [
        [activity(n) for n in range(200)],
        [activity(n) for n in range(200, 400)],
        [activity(400)],
    ]
    route = respx.get(f"{API_URL}/athlete/activities").mock(
        side_effect=[httpx.Response(200, json=page) for page in pages]
    )
    after = datetime(2026, 10, 1, tzinfo=UTC)
    before = datetime(2026, 11, 1, tzinfo=UTC)

    async with new_http_client() as http:
        activities = await StravaClient(http, "access-1").activities_between(after, before)

    assert len(activities) == 401
    assert route.call_count == 3
    first = route.calls[0].request
    assert first.headers["Authorization"] == "Bearer access-1"
    assert first.url.params["after"] == str(int(after.timestamp()))
    assert first.url.params["before"] == str(int(before.timestamp()))
    assert [call.request.url.params["page"] for call in route.calls] == ["1", "2", "3"]
    assert activities == sorted(activities, key=lambda a: a["start_date"])
