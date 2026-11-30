"""Read activities from Strava's API, one date range at a time.

Strava returns activities in pages of up to 200. This client asks for page
after page until a page comes back short. Example for a season with 450
activities: page 1 (200), page 2 (200), page 3 (50) -> stop, 3 requests.
"""

from datetime import datetime
from typing import Any

import httpx

API_URL = "https://www.strava.com/api/v3"
PAGE_SIZE = 200  # Strava's maximum


class StravaClient:
    """Activity reads for one athlete, with that athlete's access token."""

    def __init__(self, http: httpx.AsyncClient, access_token: str) -> None:
        self._http = http
        self._headers = {"Authorization": f"Bearer {access_token}"}

    async def activities_between(self, after: datetime, before: datetime) -> list[dict[str, Any]]:
        """All activities that started after `after` and before `before`, oldest first.

        Only this window is requested: the platform reads what a report needs
        instead of copying the athlete's whole history.
        """
        activities: list[dict[str, Any]] = []
        page = 1
        while True:
            response = await self._http.get(
                f"{API_URL}/athlete/activities",
                headers=self._headers,
                params={
                    "after": int(after.timestamp()),
                    "before": int(before.timestamp()),
                    "page": page,
                    "per_page": PAGE_SIZE,
                },
            )
            response.raise_for_status()
            batch: list[dict[str, Any]] = response.json()
            activities.extend(batch)
            if len(batch) < PAGE_SIZE:
                break
            page += 1
        return sorted(activities, key=lambda a: str(a["start_date"]))
