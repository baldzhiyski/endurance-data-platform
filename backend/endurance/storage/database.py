"""Database connections: one engine per database URL, one session per request."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session


@lru_cache
def get_engine(database_url: str) -> Engine:
    """The connection pool for a database. Created once, then reused.

    pool_pre_ping checks a pooled connection before using it, so a database
    restart does not surface as an error on the next request.
    """
    return create_engine(database_url, pool_pre_ping=True)


def session_scope(database_url: str) -> Iterator[Session]:
    """A session that commits when the work succeeds and rolls back when it fails.

    Example as a FastAPI dependency: the route runs between `yield` and the
    commit, so an exception in the route undoes everything it wrote.
    """
    with Session(get_engine(database_url)) as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
