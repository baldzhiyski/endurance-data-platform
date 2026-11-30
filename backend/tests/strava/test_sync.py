"""Retries, rate limits and the sync itself, against a mocked Strava."""

from datetime import UTC, datetime, timedelta

import httpx
import pytest
import respx

from endurance.sources.strava import oauth
from endurance.sources.strava.client import (
    API_URL,
    StravaAccessError,
    StravaClient,
    StravaRateLimitedError,
    rate_limit_reset,
)
from endurance.sources.strava.http import new_http_client
from endurance.sources.strava.sync import NotConnectedError, sync_recent
from endurance.storage.repository import InMemoryActivityRepository

pytestmark = pytest.mark.anyio

ACTIVITIES = f"{API_URL}/athlete/activities"
NOW = datetime(2026, 11, 30, 10, 7, tzinfo=UTC)
WINDOW = (NOW - timedelta(days=30), NOW)


async def no_wait(seconds: float) -> None:
    """Stands in for asyncio.sleep, so retries take no real time."""


def run(item_id: int, **extra: object) -> dict[str, object]:
    return {
        "id": item_id,
        "sport_type": "Run",
        "start_date": "2026-11-20T07:00:00Z",
        "moving_time": 3600,
        "distance": 10000.0,
        **extra,
    }


# Retries and rate limits ----------------------------------------------------


@respx.mock
async def test_a_server_error_is_retried_and_then_succeeds():
    route = respx.get(ACTIVITIES).mock(
        side_effect=[httpx.Response(503), httpx.Response(200, json=[run(1)])]
    )

    async with new_http_client() as http:
        found = await StravaClient(http, "t", no_wait).activities_between(*WINDOW)

    assert [a["id"] for a in found] == [1]
    assert route.call_count == 2


@respx.mock
async def test_a_timeout_is_retried():
    route = respx.get(ACTIVITIES).mock(
        side_effect=[httpx.ReadTimeout("slow"), httpx.Response(200, json=[])]
    )

    async with new_http_client() as http:
        assert await StravaClient(http, "t", no_wait).activities_between(*WINDOW) == []
    assert route.call_count == 2


@respx.mock
async def test_three_failures_give_up():
    route = respx.get(ACTIVITIES).respond(502)

    async with new_http_client() as http:
        with pytest.raises(httpx.HTTPStatusError):
            await StravaClient(http, "t", no_wait).activities_between(*WINDOW)
    assert route.call_count == 3


@respx.mock
async def test_a_rate_limit_stops_at_once_without_retrying():
    route = respx.get(ACTIVITIES).respond(429)

    async with new_http_client() as http:
        with pytest.raises(StravaRateLimitedError):
            await StravaClient(http, "t", no_wait).activities_between(*WINDOW)
    assert route.call_count == 1


@respx.mock
async def test_a_refusal_carries_stravas_reason_and_is_not_retried():
    inactive = {
        "message": "Forbidden",
        "errors": [{"resource": "Application", "field": "Status", "code": "Inactive"}],
    }
    route = respx.get(ACTIVITIES).respond(403, json=inactive)

    async with new_http_client() as http:
        with pytest.raises(StravaAccessError, match="Application Status Inactive"):
            await StravaClient(http, "t", no_wait).activities_between(*WINDOW)
    assert route.call_count == 1


@pytest.mark.parametrize(
    ("usage", "expected"),
    [
        ("201,840", datetime(2026, 11, 30, 10, 15, tzinfo=UTC)),  # 15-minute window full
        ("12,2000", datetime(2026, 12, 1, 0, 0, tzinfo=UTC)),  # daily limit full
    ],
)
def test_rate_limit_reset_time(usage, expected):
    response = httpx.Response(
        429, headers={"X-RateLimit-Limit": "200,2000", "X-RateLimit-Usage": usage}
    )

    assert rate_limit_reset(response, NOW) == expected


# Sync ----------------------------------------------------------------------


class FakeStore:
    """Holds tokens in memory, like StravaConnectionStore without a database."""

    def __init__(self, tokens: oauth.StravaTokens | None) -> None:
        self.tokens = tokens

    async def load(self, athlete_id: int) -> oauth.StravaTokens | None:
        return self.tokens

    async def save(self, athlete_id: int, tokens: oauth.StravaTokens) -> None:
        self.tokens = tokens


def tokens(expires_at: datetime) -> oauth.StravaTokens:
    return oauth.StravaTokens(777, "access-1", "refresh-1", expires_at, "read,activity:read_all")


@respx.mock
async def test_sync_imports_under_the_strava_source_and_skips_bad_data():
    respx.get(ACTIVITIES).respond(json=[run(1), run(2), run(3, moving_time=-5)])
    repository = InMemoryActivityRepository()
    store = FakeStore(tokens(NOW + timedelta(hours=5)))

    async with new_http_client() as http:
        result = await sync_recent(http, "id", "secret", store, repository, 1, 30, now=NOW)

    assert (result.fetched, result.saved, result.skipped) == (3, 2, 1)
    assert [a.source_id for a in await repository.list_activities(1, "strava")] == [1, 2]
    assert await repository.list_activities(1, "demo") == []


@respx.mock
async def test_sync_twice_keeps_one_copy():
    respx.get(ACTIVITIES).respond(json=[run(1), run(2)])
    repository = InMemoryActivityRepository()
    store = FakeStore(tokens(NOW + timedelta(hours=5)))

    async with new_http_client() as http:
        for _ in range(2):
            await sync_recent(http, "id", "secret", store, repository, 1, 30, now=NOW)

    assert len(await repository.list_activities(1, "strava")) == 2


@respx.mock
async def test_sync_refreshes_an_expiring_token_and_stores_the_new_one():
    refresh = respx.post(oauth.TOKEN_URL).respond(
        json={"access_token": "access-2", "refresh_token": "refresh-2", "expires_at": 1_900_000_000}
    )
    activities = respx.get(ACTIVITIES).respond(json=[])
    store = FakeStore(tokens(NOW + timedelta(minutes=2)))  # expires within 5 minutes

    async with new_http_client() as http:
        await sync_recent(http, "id", "secret", store, InMemoryActivityRepository(), 1, 30, now=NOW)

    assert refresh.called
    assert activities.calls.last.request.headers["Authorization"] == "Bearer access-2"
    assert store.tokens is not None and store.tokens.refresh_token == "refresh-2"


async def test_sync_without_a_connection_says_so():
    async with new_http_client() as http:
        with pytest.raises(NotConnectedError):
            await sync_recent(
                http, "id", "secret", FakeStore(None), InMemoryActivityRepository(), 1, 30
            )
