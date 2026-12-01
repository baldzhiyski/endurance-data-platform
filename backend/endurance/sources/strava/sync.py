"""Fetch an athlete's Strava activities for one time window.

One fetch, step by step:
  1. load the stored tokens; refresh and store them again if they expire soon
  2. read the window [after, now] from Strava, page by page
  3. return the activities exactly as Strava sent them

Storing them is the pipeline's job (endurance/pipeline/ingest.py): it keeps
these payloads unchanged in the raw layer and builds activities from them.
The route in api/strava.py chooses the window and joins the two.
"""

import asyncio
from datetime import UTC, datetime
from typing import Any, Protocol

import httpx

from endurance.sources.strava import oauth
from endurance.sources.strava.client import Sleep, StravaClient

SOURCE = "strava"

# The window of a first import, when nothing has been imported yet.
DEFAULT_BACKFILL_DAYS = 180


class TokenStore(Protocol):
    """Where tokens live. StravaConnectionStore in production, a fake in tests."""

    async def load(self, athlete_id: int) -> oauth.StravaTokens | None: ...

    async def save(self, athlete_id: int, tokens: oauth.StravaTokens) -> None: ...


class NotConnectedError(Exception):
    """The athlete has not connected Strava yet."""


async def fetch_window(
    http: httpx.AsyncClient,
    client_id: str,
    client_secret: str,
    store: TokenStore,
    athlete_id: int,
    after: datetime,
    now: datetime | None = None,
    sleep: Sleep | None = None,
) -> list[dict[str, Any]]:
    """The athlete's Strava activities that started between `after` and now, as raw JSON."""
    tokens = await store.load(athlete_id)
    if tokens is None:
        raise NotConnectedError("Connect Strava first.")
    current = now or datetime.now(UTC)
    if tokens.needs_refresh(current):
        tokens = await oauth.refresh(http, client_id, client_secret, tokens)
        # Strava may rotate the refresh token: the old one stops working.
        await store.save(athlete_id, tokens)

    client = StravaClient(http, tokens.access_token, sleep or asyncio.sleep)
    return await client.activities_between(after, current)
