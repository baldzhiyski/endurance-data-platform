"""Save and load an athlete's Strava connection, encrypting the tokens on the way in.

store = StravaConnectionStore(session, cipher)
await store.save(athlete_id=1, tokens=tokens)   # insert, or replace an older connection
await store.load(athlete_id=1)                  # StravaTokens, or None if not connected
"""

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from endurance.sources.strava.oauth import StravaTokens
from endurance.storage.crypto import TokenCipher
from endurance.storage.models import StravaConnectionRow


class StravaConnectionStore:
    def __init__(self, session: AsyncSession, cipher: TokenCipher) -> None:
        self._session = session
        self._cipher = cipher

    async def save(self, athlete_id: int, tokens: StravaTokens) -> None:
        """Store the tokens for an athlete, replacing any earlier connection."""
        values = {
            "athlete_id": athlete_id,
            "strava_athlete_id": tokens.strava_athlete_id,
            "access_token_encrypted": self._cipher.encrypt(tokens.access_token),
            "refresh_token_encrypted": self._cipher.encrypt(tokens.refresh_token),
            "expires_at": tokens.expires_at,
            "scope": tokens.scope,
        }
        statement = insert(StravaConnectionRow).values(values)
        await self._session.execute(
            statement.on_conflict_do_update(
                index_elements=[StravaConnectionRow.athlete_id],
                set_={k: statement.excluded[k] for k in values if k != "athlete_id"},
            )
        )

    async def load(self, athlete_id: int) -> StravaTokens | None:
        row = await self._session.get(StravaConnectionRow, athlete_id)
        if row is None:
            return None
        return StravaTokens(
            strava_athlete_id=row.strava_athlete_id,
            access_token=self._cipher.decrypt(row.access_token_encrypted),
            refresh_token=self._cipher.decrypt(row.refresh_token_encrypted),
            expires_at=row.expires_at,
            scope=row.scope,
        )

    async def remove(self, athlete_id: int) -> None:
        """Forget the connection, for example when the athlete disconnects."""
        await self._session.execute(
            delete(StravaConnectionRow).where(StravaConnectionRow.athlete_id == athlete_id)
        )
