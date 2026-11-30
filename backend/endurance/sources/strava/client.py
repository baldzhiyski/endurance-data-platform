"""Read activities from Strava's API, one date range at a time.

Strava returns activities in pages of up to 200. This client asks for page
after page until a page comes back short. Example for a season with 450
activities: page 1 (200), page 2 (200), page 3 (50) -> stop, 3 requests.

Failures, and what the client does about them:
  network error, timeout, 500/502/503/504   retry up to 3 attempts, waiting
                                            about 0.5 s, then 1 s (with jitter)
  429 Too Many Requests                     stop and raise StravaRateLimitedError
                                            with the time the limit resets
  401/403                                   stop and raise StravaAccessError with
                                            Strava's reason (no retry: it will not change)
Strava counts requests in 15-minute windows (reset at :00, :15, :30, :45 UTC)
and per day (reset at midnight UTC). Waiting up to 15 minutes inside one web
request would only time out, so the caller gets the reset time instead.
"""

import asyncio
import random
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

API_URL = "https://www.strava.com/api/v3"
PAGE_SIZE = 200  # Strava's maximum
MAX_ATTEMPTS = 3
RETRYABLE_STATUS = {500, 502, 503, 504}

Sleep = Callable[[float], Awaitable[None]]


class StravaAccessError(Exception):
    """Strava refused the request (401 or 403). The message carries Strava's reason.

    Example: an API application that Strava marked inactive answers every call with
        403 {"errors": [{"resource": "Application", "field": "Status", "code": "Inactive"}]}
    which becomes "Strava refused: Application Status Inactive".
    """


def access_error(response: httpx.Response) -> StravaAccessError:
    try:
        errors = response.json().get("errors", [])
        reason = "; ".join(
            " ".join(str(e.get(k, "")) for k in ("resource", "field", "code")).strip()
            for e in errors
        )
    except (ValueError, AttributeError):
        reason = ""
    return StravaAccessError(f"Strava refused: {reason or response.reason_phrase}")


class StravaRateLimitedError(Exception):
    """Strava's request limit is used up until `retry_at`."""

    def __init__(self, retry_at: datetime) -> None:
        super().__init__(f"Strava's rate limit is reached until {retry_at:%H:%M} UTC.")
        self.retry_at = retry_at


def backoff_seconds(attempt: int) -> float:
    """Wait before retry number `attempt`: 0.5 s, 1 s, 2 s, ... each +-20 %.

    The randomness (jitter) keeps many clients that failed together from all
    retrying at the same moment.
    """
    return 0.5 * 2.0 ** (attempt - 1) * random.uniform(0.8, 1.2)


def rate_limit_reset(response: httpx.Response, now: datetime) -> datetime:
    """When a 429 lifts, from Strava's usage headers.

    Example headers: X-RateLimit-Limit: 200,2000   X-RateLimit-Usage: 201,840
    The first number is the 15-minute window, the second the day. Here the
    15-minute window is full, so at 10:07 the answer is 10:15. If the daily
    number were full, the answer would be the next midnight UTC.
    """
    try:
        limits = [int(n) for n in response.headers["X-RateLimit-Limit"].split(",")]
        usage = [int(n) for n in response.headers["X-RateLimit-Usage"].split(",")]
        daily_exhausted = usage[1] >= limits[1]
    except (KeyError, ValueError, IndexError):
        daily_exhausted = False
    if daily_exhausted:
        return (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    quarter = now.replace(minute=now.minute - now.minute % 15, second=0, microsecond=0)
    return quarter + timedelta(minutes=15)


class StravaClient:
    """Activity reads for one athlete, with that athlete's access token."""

    def __init__(
        self, http: httpx.AsyncClient, access_token: str, sleep: Sleep = asyncio.sleep
    ) -> None:
        self._http = http
        self._headers = {"Authorization": f"Bearer {access_token}"}
        self._sleep = sleep  # tests pass a fake, so retries take no real time

    async def activities_between(self, after: datetime, before: datetime) -> list[dict[str, Any]]:
        """All activities that started after `after` and before `before`, oldest first.

        Only this window is requested: the platform reads what a report needs
        instead of copying the athlete's whole history.
        """
        activities: list[dict[str, Any]] = []
        page = 1
        while True:
            response = await self._get(
                f"{API_URL}/athlete/activities",
                {
                    "after": int(after.timestamp()),
                    "before": int(before.timestamp()),
                    "page": page,
                    "per_page": PAGE_SIZE,
                },
            )
            batch: list[dict[str, Any]] = response.json()
            activities.extend(batch)
            if len(batch) < PAGE_SIZE:
                break
            page += 1
        return sorted(activities, key=lambda a: str(a["start_date"]))

    async def _get(self, url: str, params: dict[str, int]) -> httpx.Response:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            last_try = attempt == MAX_ATTEMPTS
            try:
                response = await self._http.get(url, headers=self._headers, params=params)
            except httpx.TransportError:
                if last_try:
                    raise
                await self._sleep(backoff_seconds(attempt))
                continue
            if response.status_code in (401, 403):
                raise access_error(response)
            if response.status_code == 429:
                raise StravaRateLimitedError(rate_limit_reset(response, datetime.now(UTC)))
            if response.status_code in RETRYABLE_STATUS and not last_try:
                await self._sleep(backoff_seconds(attempt))
                continue
            response.raise_for_status()
            return response
        raise AssertionError("unreachable: the last attempt returns or raises")
