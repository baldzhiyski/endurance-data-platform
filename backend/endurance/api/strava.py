"""Connect the athlete's Strava account.

    GET    /api/strava/status      is Strava configured, is this athlete connected?
    GET    /api/strava/connect     sends the browser to Strava's approval page
    GET    /api/strava/callback    Strava sends the browser back here with a code
    POST   /api/strava/sync        import what is new since the last sync
                                   (the first sync reads the last 180 days)
    DELETE /api/strava/connection  revoke access at Strava, forget the tokens and
                                   delete everything imported

The callback ends with a redirect to the dashboard, for example
/?strava=connected or /?strava=denied, so the dashboard can show the outcome.
"""

import contextlib
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, Cookie, Depends, HTTPException, Query, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from endurance.api.dependencies import DEMO_ATHLETE_ID, SettingsDep
from endurance.pipeline.ingest import forget, ingest, read_cursor, window_start
from endurance.sources.strava import oauth
from endurance.sources.strava.client import StravaAccessError, StravaRateLimitedError
from endurance.sources.strava.http import new_http_client
from endurance.sources.strava.sync import (
    DEFAULT_BACKFILL_DAYS,
    SOURCE,
    NotConnectedError,
    fetch_window,
)
from endurance.storage.connections import StravaConnectionStore
from endurance.storage.crypto import TokenCipher
from endurance.storage.database import session_scope
from endurance.storage.repository import SqlActivityRepository

strava_router = APIRouter(prefix="/api/strava", tags=["strava"])

STATE_COOKIE = "strava_oauth_state"
# The single local athlete until accounts arrive in slice 6.
ATHLETE_ID = DEMO_ATHLETE_ID


@dataclass(frozen=True)
class StravaApp:
    """Everything the Strava routes need from the settings, checked once."""

    client_id: str
    client_secret: str
    redirect_uri: str
    cipher: TokenCipher
    database_url: str


def strava_app(settings: SettingsDep) -> StravaApp:
    """The Strava configuration, or a 503 that says exactly what is missing."""
    missing = [
        name
        for name, value in [
            ("ENDURANCE_STRAVA_CLIENT_ID", settings.strava_client_id),
            ("ENDURANCE_STRAVA_CLIENT_SECRET", settings.strava_client_secret),
            ("ENDURANCE_TOKEN_ENCRYPTION_KEY", settings.token_encryption_key),
            ("ENDURANCE_DATABASE_URL", settings.database_url),
        ]
        if not value or (hasattr(value, "get_secret_value") and not value.get_secret_value())
    ]
    if missing:
        raise HTTPException(
            status_code=503, detail=f"Strava is not set up. Missing: {', '.join(missing)}."
        )
    assert settings.strava_client_id and settings.strava_client_secret  # checked above
    assert settings.token_encryption_key and settings.database_url
    return StravaApp(
        client_id=settings.strava_client_id,
        client_secret=settings.strava_client_secret.get_secret_value(),
        redirect_uri=settings.strava_redirect_uri,
        cipher=TokenCipher(settings.token_encryption_key.get_secret_value()),
        database_url=settings.database_url,
    )


StravaAppDep = Annotated[StravaApp, Depends(strava_app)]


async def http_client() -> AsyncIterator[httpx.AsyncClient]:
    """An HTTP client for calls to Strava, closed after the request."""
    async with new_http_client() as client:
        yield client


async def database_session(app: StravaAppDep) -> AsyncIterator[AsyncSession]:
    async for session in session_scope(app.database_url):
        yield session


HttpDep = Annotated[httpx.AsyncClient, Depends(http_client)]
SessionDep = Annotated[AsyncSession, Depends(database_session)]


class StravaStatus(BaseModel):
    configured: bool
    connected: bool
    strava_athlete_id: int | None = None
    scope: str | None = None


@strava_router.get("/status")
async def status(settings: SettingsDep) -> StravaStatus:
    """Whether the dashboard should offer "Connect Strava" or show the connection."""
    try:
        app = strava_app(settings)
    except HTTPException:
        return StravaStatus(configured=False, connected=False)
    async for session in session_scope(app.database_url):
        tokens = await StravaConnectionStore(session, app.cipher).load(ATHLETE_ID)
    if tokens is None:
        return StravaStatus(configured=True, connected=False)
    return StravaStatus(
        configured=True,
        connected=True,
        strava_athlete_id=tokens.strava_athlete_id,
        scope=tokens.scope,
    )


@strava_router.get("/connect")
def connect(app: StravaAppDep, request: Request) -> RedirectResponse:
    """Start the sign-in: remember a random state in a cookie, then go to Strava.

    The cookie must live on the same address Strava returns to. Browsers treat
    127.0.0.1:8000 and localhost:8000 as different sites, so a sign-in started
    on one cannot finish on the other. Example: the dashboard is open on
    http://127.0.0.1:8000 and the redirect URI is http://localhost:8000/...;
    this route first sends the browser to http://localhost:8000/api/strava/connect
    and starts the sign-in there.
    """
    registered = urlsplit(app.redirect_uri)
    if (request.url.hostname, request.url.port) != (registered.hostname, registered.port):
        return RedirectResponse(f"{registered.scheme}://{registered.netloc}/api/strava/connect")

    state = oauth.new_state()
    response = RedirectResponse(oauth.authorize_url(app.client_id, app.redirect_uri, state))
    # httponly: page scripts cannot read it. samesite=lax: still sent when
    # Strava redirects the browser back to us.
    response.set_cookie(
        STATE_COOKIE, state, max_age=600, httponly=True, samesite="lax", path="/api/strava"
    )
    return response


@strava_router.get("/callback")
async def callback(
    app: StravaAppDep,
    http: HttpDep,
    session: SessionDep,
    state: Annotated[str, Query()],
    code: Annotated[str | None, Query()] = None,
    scope: Annotated[str, Query()] = "",
    error: Annotated[str | None, Query()] = None,
    expected_state: Annotated[str | None, Cookie(alias=STATE_COOKIE)] = None,
) -> RedirectResponse:
    """Finish the sign-in Strava started. Every outcome ends on the dashboard."""
    if expected_state is None or state != expected_state:
        # Not the browser that started the sign-in, or the attempt expired.
        raise HTTPException(
            status_code=400,
            detail="Sign-in expired or started on another address. Click Connect again.",
        )
    if error or code is None:
        return _back_to_dashboard("denied")
    if not oauth.granted_activity_access(scope):
        return _back_to_dashboard("missing-scope")

    try:
        tokens = await oauth.exchange_code(http, app.client_id, app.client_secret, code, scope)
    except oauth.StravaAuthError:
        return _back_to_dashboard("failed")

    await SqlActivityRepository(session).ensure_athlete(ATHLETE_ID, "Athlete", "Europe/Berlin")
    await StravaConnectionStore(session, app.cipher).save(ATHLETE_ID, tokens)
    return _back_to_dashboard("connected")


class SyncOut(BaseModel):
    after: datetime
    before: datetime
    received: int  # activities Strava returned for the window
    landed: int  # new or edited ones, stored in the raw layer
    unchanged: int  # already stored exactly like this
    saved: int  # activities written to the dashboard's table
    rejected: int  # activities with data the domain rejects, e.g. a negative duration


@strava_router.post("/sync")
async def sync(
    app: StravaAppDep,
    http: HttpDep,
    session: SessionDep,
    days: Annotated[
        int | None,
        Query(ge=1, le=730, description="Re-read this many days instead of syncing incrementally"),
    ] = None,
) -> SyncOut:
    """Import new and edited activities. Safe to repeat: unchanged activities are skipped.

    Without ?days= the sync continues from the last one (see window_start);
    with it, the whole window is read again, e.g. ?days=730 for two years.
    """
    now = datetime.now(UTC)
    cursor = None if days else await read_cursor(session, ATHLETE_ID, SOURCE)
    after = window_start(cursor, now, days or DEFAULT_BACKFILL_DAYS)
    try:
        payloads = await fetch_window(
            http,
            app.client_id,
            app.client_secret,
            StravaConnectionStore(session, app.cipher),
            ATHLETE_ID,
            after,
            now,
        )
    except NotConnectedError as error:
        raise HTTPException(status_code=409, detail="Connect Strava first.") from error
    except StravaRateLimitedError as error:
        wait = max(1, int((error.retry_at - datetime.now(UTC)).total_seconds()))
        raise HTTPException(
            status_code=429, detail=str(error), headers={"Retry-After": str(wait)}
        ) from error
    except oauth.StravaAuthError as error:
        raise HTTPException(
            status_code=401, detail="Strava no longer accepts this connection. Connect again."
        ) from error
    except StravaAccessError as error:
        # 502: the problem is upstream at Strava, not in the request we received.
        hint = " Check your app at strava.com/settings/api." if "Application" in str(error) else ""
        raise HTTPException(status_code=502, detail=f"{error}.{hint}") from error
    result = await ingest(session, ATHLETE_ID, SOURCE, payloads, now)
    return SyncOut(
        after=after,
        before=now,
        received=result.received,
        landed=result.landed,
        unchanged=result.unchanged,
        saved=result.saved,
        rejected=result.rejected,
    )


@strava_router.delete("/connection", status_code=204)
async def disconnect(app: StravaAppDep, http: HttpDep, session: SessionDep) -> Response:
    """Revoke the app's access at Strava, then delete the tokens and all imported data."""
    store = StravaConnectionStore(session, app.cipher)
    tokens = await store.load(ATHLETE_ID)
    if tokens is not None:
        # Best effort: the tokens are forgotten here even if Strava is unreachable.
        with contextlib.suppress(httpx.HTTPError):
            await http.post(oauth.DEAUTHORIZE_URL, data={"access_token": tokens.access_token})
        await store.remove(ATHLETE_ID)
    # Raw payloads, activities and the cursor: nothing from Strava stays behind.
    await forget(session, ATHLETE_ID, SOURCE)
    return Response(status_code=204)


def _back_to_dashboard(outcome: str) -> RedirectResponse:
    response = RedirectResponse(f"/?strava={outcome}", status_code=303)
    response.delete_cookie(STATE_COOKIE, path="/api/strava")
    return response
