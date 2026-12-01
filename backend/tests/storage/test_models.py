"""Storage models and the row <-> domain mapping. No PostgreSQL needed yet."""

from datetime import UTC, timedelta, timezone

from sqlalchemy import create_engine, inspect

from endurance.domain.training import Activity
from endurance.storage.mapping import to_domain, to_row
from endurance.storage.models import Base


def test_every_demo_activity_survives_a_round_trip(demo: list[Activity]) -> None:
    rows = [to_row(activity, athlete_id=1, source="demo") for activity in demo]

    assert [to_domain(row) for row in rows] == demo
    assert {(row.athlete_id, row.source) for row in rows} == {(1, "demo")}


def test_rows_from_postgres_come_back_in_utc(demo: list[Activity]) -> None:
    row = to_row(demo[0], athlete_id=1, source="demo")
    # Simulate a connection set to Berlin time: same instant, different offset.
    row.started_at = demo[0].started_at.astimezone(timezone(timedelta(hours=1)))

    activity = to_domain(row)

    assert activity.started_at == demo[0].started_at
    assert activity.started_at.tzinfo is UTC


def test_tables_can_be_created() -> None:
    """A smoke test of the table definitions, on an in-memory SQLite database.

    SQLite has no schemas, so the raw tables are left out here; the migration
    tests build them in PostgreSQL.
    """
    engine = create_engine("sqlite://")
    public = [table for table in Base.metadata.sorted_tables if table.schema is None]
    Base.metadata.create_all(engine, tables=public)

    tables = inspect(engine)
    assert set(tables.get_table_names()) == {
        "athletes",
        "activities",
        "strava_connections",
        "ingestion_cursors",
    }
    constraints = tables.get_unique_constraints("activities")
    assert [c["column_names"] for c in constraints] == [["athlete_id", "source", "source_id"]]


def test_async_url_switches_driver_and_keeps_the_ssl_choice() -> None:
    from endurance.storage.database import async_url

    assert async_url("postgresql+psycopg://u:pw@127.0.0.1:5432/db?sslmode=disable") == (
        "postgresql+asyncpg://u:pw@127.0.0.1:5432/db?ssl=disable"
    )
    assert async_url("postgresql+psycopg://u:pw@host/db") == "postgresql+asyncpg://u:pw@host/db"
