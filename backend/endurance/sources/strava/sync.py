"""Import an athlete's recent Strava activities into the repository.

One sync, step by step:
  1. load the stored tokens; refresh and store them again if they expire soon
  2. read the window [now - days, now] from Strava, page by page
  3. map each activity and run it through normalize_activity, like demo data
  4. upsert them under source "strava": running a sync twice changes nothing

Example result for days=180 on a small account:
    SyncResult(fetched=37, saved=36, skipped=1, ...)   # one activity had bad data
"""

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol

import httpx

from endurance.domain.errors import InvalidActivityError
from endurance.domain.training import normalize_activity
from endurance.sources.strava import oauth
from endurance.sources.strava.client import Sleep, StravaClient
from endurance.sources.strava.mapping import to_summary
from endurance.storage.repository import ActivityRepository

SOURCE = "strava"


class TokenStore(Protocol):
    """Where tokens live. StravaConnectionStore in production, a fake in tests."""

    async def load(self, athlete_id: int) -> oauth.StravaTokens | None: ...

    async def save(self, athlete_id: int, tokens: oauth.StravaTokens) -> None: ...


class NotConnectedError(Exception):
    """The athlete has not connected Strava yet."""


@dataclass(frozen=True)
class SyncResult:
    fetched: int  # activities Strava returned
    saved: int  # activities stored
    skipped: int  # activities with data the domain rejects, e.g. a negative duration
    after: datetime
    before: datetime


async def sync_recent(
    http: httpx.AsyncClient,
    client_id: str,
    client_secret: str,
    store: TokenStore,
    repository: ActivityRepository,
    athlete_id: int,
    days: int,
    now: datetime | None = None,
    sleep: Sleep | None = None,
) -> SyncResult:
    """Import the last `days` days of an athlete's Strava activities."""
    tokens = await store.load(athlete_id)
    if tokens is None:
        raise NotConnectedError("Connect Strava first.")
    current = now or datetime.now(UTC)
    if tokens.needs_refresh(current):
        tokens = await oauth.refresh(http, client_id, client_secret, tokens)
        # Strava may rotate the refresh token: the old one stops working.
        await store.save(athlete_id, tokens)

    client = StravaClient(http, tokens.access_token, sleep or asyncio.sleep)
    after = current - timedelta(days=days)
    raw = await client.activities_between(after, current)

    activities = []
    skipped = 0
    for item in raw:
        try:
            activities.append(normalize_activity(to_summary(item)))
        except (InvalidActivityError, KeyError, ValueError, TypeError):
            skipped += 1
    saved = await repository.save_activities(athlete_id, SOURCE, activities)
    return SyncResult(fetched=len(raw), saved=saved, skipped=skipped, after=after, before=current)
