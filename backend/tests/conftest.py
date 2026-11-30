"""Fixtures shared by every test module."""

import os
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from endurance.domain.training import Activity
from endurance.sources.demo import load_demo_activities
from endurance.storage.database import async_url


@pytest.fixture
def demo() -> list[Activity]:
    """The ten synthetic demo activities, normalized."""
    return load_demo_activities()


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    """Async tests marked with pytest.mark.anyio run on asyncio, the loop the app uses."""
    return "asyncio"


# PostgreSQL fixtures for integration tests ------------------------------------
#
# Set ENDURANCE_TEST_DATABASE_URL to run them; without it they are skipped, so
# `uv run pytest` still works on a laptop without Docker. Locally:
#
#     docker compose up -d db
#     $env:ENDURANCE_TEST_DATABASE_URL = "postgresql+psycopg://endurance:endurance@127.0.0.1:5432/endurance_test?sslmode=disable"
#     uv run pytest -m integration
#
# Each test runs inside a transaction that is rolled back afterwards, so tests
# never see each other's rows and leave the database as they found it.

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def database_url() -> str:
    """The test database, migrated to the newest schema once per test run."""
    url = os.environ.get("ENDURANCE_TEST_DATABASE_URL")
    if not url:
        pytest.skip("ENDURANCE_TEST_DATABASE_URL is not set")
    # A guard against pointing tests at real data by mistake.
    database = make_url(url).database or ""
    if not database.endswith("_test"):
        pytest.fail(f"Refusing to test against {database!r}: use a database named *_test.")
    # Build the schema with the real migrations, so the migrations are tested too.
    # Alembic itself is synchronous, so it gets a normal psycopg connection.
    engine = create_engine(url)
    config = Config(toml_file=str(BACKEND / "pyproject.toml"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    engine.dispose()
    return url


@pytest.fixture
async def session(database_url: str) -> AsyncIterator[AsyncSession]:
    engine = create_async_engine(async_url(database_url))
    async with engine.connect() as connection:
        outer = await connection.begin()
        # The code under test may commit; with savepoints those commits stay
        # inside the outer transaction, which is rolled back below.
        session = AsyncSession(bind=connection, join_transaction_mode="create_savepoint")
        yield session
        await session.close()
        await outer.rollback()
    await engine.dispose()
