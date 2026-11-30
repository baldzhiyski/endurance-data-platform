"""Signing in with Strava (OAuth 2.0, authorization code flow).

The flow, step by step:
  1. The app sends the browser to Strava's authorize page (authorize_url).
  2. The athlete approves; Strava sends the browser back to our redirect URI
     with a one-time `code` and the `state` we sent out.
  3. The app trades the code for tokens (exchange_code):
       access_token   used on every API call, expires after about 6 hours
       refresh_token  used to get a new access token (refresh)
       expires_at     when the access token stops working, as a Unix time
  4. Before each API call, refresh the access token if it is about to expire.

`state` is a random value that only our browser session knows. Checking it in
step 2 stops another site from completing a sign-in on the athlete's behalf.
"""

import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx

AUTHORIZE_URL = "https://www.strava.com/oauth/authorize"
TOKEN_URL = "https://www.strava.com/oauth/token"
DEAUTHORIZE_URL = "https://www.strava.com/oauth/deauthorize"
# read: the athlete's profile. activity:read_all: all activities, private ones too.
SCOPE = "read,activity:read_all"
# Refresh a little early, so a token never expires in the middle of a sync.
REFRESH_MARGIN = timedelta(minutes=5)


@dataclass(frozen=True)
class StravaTokens:
    strava_athlete_id: int
    access_token: str
    refresh_token: str
    expires_at: datetime
    scope: str

    def needs_refresh(self, now: datetime | None = None) -> bool:
        """True when the access token expires within the next five minutes.

        Example: expires_at 12:00, now 11:56 -> True; now 11:50 -> False.
        """
        return (now or datetime.now(UTC)) >= self.expires_at - REFRESH_MARGIN


class StravaAuthError(Exception):
    """Strava refused a code or a refresh token, or the athlete declined access."""


def new_state() -> str:
    """A random, unguessable value for the `state` parameter."""
    return secrets.token_urlsafe(24)


def authorize_url(client_id: str, redirect_uri: str, state: str) -> str:
    """Strava's approval page for this app.

    Example:
        https://www.strava.com/oauth/authorize?client_id=12345&redirect_uri=...
        &response_type=code&approval_prompt=auto&scope=read%2Cactivity%3Aread_all&state=...
    """
    query = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "approval_prompt": "auto",  # skip the approval page if already approved
        "scope": SCOPE,
        "state": state,
    }
    return f"{AUTHORIZE_URL}?{urlencode(query)}"


def granted_activity_access(scope: str) -> bool:
    """Strava lets the athlete untick scopes. Without activity access the app is useless.

    granted_activity_access("read,activity:read_all") -> True
    granted_activity_access("read")                   -> False
    """
    granted = set(scope.split(","))
    return bool(granted & {"activity:read", "activity:read_all"})


async def exchange_code(
    http: httpx.AsyncClient, client_id: str, client_secret: str, code: str, scope: str
) -> StravaTokens:
    """Step 3: trade the one-time code from the redirect for tokens."""
    body = await _post_token(
        http,
        {
            "client_id": client_id,
            "client_secret": client_secret,
            "code": code,
            "grant_type": "authorization_code",
        },
    )
    return StravaTokens(
        strava_athlete_id=int(body["athlete"]["id"]),
        access_token=body["access_token"],
        refresh_token=body["refresh_token"],
        expires_at=datetime.fromtimestamp(body["expires_at"], UTC),
        scope=scope,
    )


async def refresh(
    http: httpx.AsyncClient, client_id: str, client_secret: str, tokens: StravaTokens
) -> StravaTokens:
    """Step 4: get a fresh access token. Strava may also rotate the refresh token."""
    body = await _post_token(
        http,
        {
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": tokens.refresh_token,
            "grant_type": "refresh_token",
        },
    )
    return StravaTokens(
        strava_athlete_id=tokens.strava_athlete_id,
        access_token=body["access_token"],
        refresh_token=body["refresh_token"],
        expires_at=datetime.fromtimestamp(body["expires_at"], UTC),
        scope=tokens.scope,
    )


async def _post_token(http: httpx.AsyncClient, form: dict[str, str]) -> dict:  # type: ignore[type-arg]
    response = await http.post(TOKEN_URL, data=form)
    if response.status_code in (400, 401):
        # A used or expired code, a revoked refresh token, or a wrong secret.
        raise StravaAuthError(f"Strava rejected the request: {response.text[:200]}")
    response.raise_for_status()
    body: dict = response.json()  # type: ignore[type-arg]
    return body
