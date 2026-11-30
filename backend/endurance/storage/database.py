"""Database connections: one async engine per database, one session per request.

ENDURANCE_DATABASE_URL names the psycopg driver, which Alembic uses for
migrations. The app talks to the same database through asyncpg, an async
driver, so the URL is rewritten:
    postgresql+psycopg://user:pw@host/db  ->  postgresql+asyncpg://user:pw@host/db
"""

from collections.abc import AsyncIterator
from functools import lru_cache

from sqlalchemy import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine


def async_url(database_url: str) -> str:
    """The same database, reached through the asyncpg driver.

    libpq's `sslmode` option (understood by psycopg and Alembic) is passed to
    asyncpg as `ssl`, which accepts the same values:
        postgresql+psycopg://u:pw@127.0.0.1/db?sslmode=disable
        -> postgresql+asyncpg://u:pw@127.0.0.1/db?ssl=disable
    """
    url = make_url(database_url)
    query = dict(url.query)
    sslmode = query.pop("sslmode", None)
    if sslmode is not None:
        query["ssl"] = sslmode
    return url.set(drivername="postgresql+asyncpg", query=query).render_as_string(
        hide_password=False
    )


@lru_cache
def get_engine(database_url: str) -> AsyncEngine:
    """The connection pool for a database. Created once, then reused.

    pool_pre_ping checks a pooled connection before using it, so a database
    restart does not surface as an error on the next request.
    """
    return create_async_engine(async_url(database_url), pool_pre_ping=True)


async def session_scope(database_url: str) -> AsyncIterator[AsyncSession]:
    """A session that commits when the work succeeds and rolls back when it fails.

    Example as a FastAPI dependency: the route runs between `yield` and the
    commit, so an exception in the route undoes everything it wrote.
    """
    async with AsyncSession(get_engine(database_url)) as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
