"""PostgreSQL fixtures for integration tests.

Set ENDURANCE_TEST_DATABASE_URL to run them; without it they are skipped, so
`uv run pytest` still works on a laptop without Docker. Locally:

    docker compose up -d db
    $env:ENDURANCE_TEST_DATABASE_URL = "postgresql+psycopg://endurance:endurance@127.0.0.1:5432/endurance_test"
    uv run pytest -m integration

Each test runs inside a transaction that is rolled back afterwards, so tests
never see each other's rows and leave the database as they found it.
"""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

BACKEND = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    url = os.environ.get("ENDURANCE_TEST_DATABASE_URL")
    if not url:
        pytest.skip("ENDURANCE_TEST_DATABASE_URL is not set")
    engine = create_engine(url)
    # A guard against pointing tests at real data by mistake.
    if not str(engine.url.database).endswith("_test"):
        pytest.fail(
            f"Refusing to test against {engine.url.database!r}: use a database named *_test."
        )
    # Build the schema with the real migrations, so the migrations are tested too.
    config = Config(toml_file=str(BACKEND / "pyproject.toml"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    connection = engine.connect()
    outer = connection.begin()
    # The code under test may commit; with savepoints those commits stay
    # inside the outer transaction, which is rolled back below.
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    yield session
    session.close()
    outer.rollback()
    connection.close()
