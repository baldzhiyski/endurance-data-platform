"""dbt against the test database: the marts agree with the API, bad data is stopped.

dbt connects on its own, so it cannot see rows inside a test's rolled-back
transaction. These tests therefore commit the season for athlete 9001 and
delete that athlete again afterwards. Each dbt run takes a few seconds.
"""

from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import delete, insert, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from endurance.domain.reports import summarize_periods, workload_history
from endurance.pipeline.ingest import ingest
from endurance.pipeline.transform import dbt_environment, run_dbt
from endurance.sources.season import generate_season, load_season_activities
from endurance.storage.database import async_url
from endurance.storage.models import ActivityRow, AthleteRow
from endurance.storage.repository import SqlActivityRepository

ATHLETE = 9001
BERLIN = ZoneInfo("Europe/Berlin")


def test_dbt_gets_the_connection_from_the_database_url():
    env = dbt_environment("postgresql+psycopg://u:pw@db.local:6543/endurance?sslmode=disable")

    assert env == {
        "DBT_HOST": "db.local",
        "DBT_PORT": "6543",
        "DBT_USER": "u",
        "DBT_PASSWORD": "pw",
        "DBT_DBNAME": "endurance",
        "DBT_SSLMODE": "disable",
    }


@pytest.fixture
async def engine(database_url: str) -> AsyncIterator[AsyncEngine]:
    """The demo season committed for ATHLETE, removed again after the test."""
    engine = create_async_engine(async_url(database_url))
    async with AsyncSession(engine) as session:
        await SqlActivityRepository(session).ensure_athlete(ATHLETE, "dbt test", "Europe/Berlin")
        await ingest(session, ATHLETE, "demo", generate_season())
        await session.commit()
    yield engine
    async with engine.begin() as connection:
        # CASCADE removes the athlete's raw payloads, activities and cursor.
        await connection.execute(delete(AthleteRow).where(AthleteRow.id == ATHLETE))
    await engine.dispose()


async def rows(engine: AsyncEngine, sql: str) -> list[tuple]:
    """Query results, with PostgreSQL's exact numerics (Decimal) turned into floats."""
    async with engine.connect() as connection:
        result = await connection.execute(text(sql), {"athlete": ATHLETE})
        return [tuple(float(v) if isinstance(v, Decimal) else v for v in row) for row in result]


@pytest.mark.integration
@pytest.mark.anyio
async def test_the_weekly_mart_matches_the_api_calculation(engine, database_url):
    result = run_dbt(database_url)
    assert result.ok, result.problems

    mart = await rows(
        engine,
        """select week_start, sport, sessions, moving_seconds, distance_meters,
                  pace_seconds_per_km, average_heart_rate_bpm
           from marts.weekly_training where athlete_id = :athlete and source = 'demo'""",
    )
    expected = [
        (
            week.start,
            sport,
            totals.sessions,
            totals.moving_seconds,
            totals.distance_meters,
            totals.pace_seconds_per_km,
            totals.average_heart_rate_bpm,
        )
        for week in summarize_periods(load_season_activities(), BERLIN, "week")
        for sport, totals in week.totals_by_sport.items()
    ]
    assert len(mart) == len(expected)
    by_key = {(week, sport): values for week, sport, *values in mart}
    for week, sport, *values in expected:
        # SQL and Python round floats differently in the last digits; None must stay None.
        for got, want in zip(by_key[(week, sport)], values, strict=True):
            assert got == want if want is None else got == pytest.approx(want, rel=1e-9)


@pytest.mark.integration
@pytest.mark.anyio
async def test_the_load_mart_matches_the_api_calculation(engine, database_url):
    assert run_dbt(database_url).ok

    mart = await rows(
        engine,
        """select local_date, acute_seconds, acute_chronic_ratio from marts.daily_load
           where athlete_id = :athlete and source = 'demo' order by local_date""",
    )
    first, last = mart[0][0], mart[-1][0]
    expected = workload_history(load_season_activities(), first, last, BERLIN)
    assert [(d, int(a)) for d, a, _ in mart] == [(e.day, e.acute_seconds) for e in expected]
    assert [r for *_, r in mart] == pytest.approx([e.ratio for e in expected])
    assert last == date(2026, 11, 28)  # the race, the season's last session


@pytest.mark.integration
@pytest.mark.anyio
async def test_an_implausible_value_stops_the_marts_and_is_reported(engine, database_url):
    assert run_dbt(database_url).ok
    marts_before = await rows(
        engine, "select count(*) from marts.fct_activities where athlete_id = :athlete"
    )

    # A chest strap glitch: 400 bpm. Python accepts it (it is not negative);
    # the data contract in dbt/models/staging/_staging.yml does not.
    async with engine.begin() as connection:
        await connection.execute(
            insert(ActivityRow).values(
                athlete_id=ATHLETE,
                source="demo",
                source_id=99_999,
                sport="run",
                started_at=datetime(2026, 11, 29, 8, 0, tzinfo=UTC),
                moving_seconds=1800,
                average_heart_rate_bpm=400,
            )
        )
    result = run_dbt(database_url)

    assert not result.ok
    failed = {node.name: node for node in result.problems}
    heart_rate = next(n for name, n in failed.items() if "average_heart_rate" in name)
    assert (heart_rate.status, heart_rate.failures) == ("fail", 1)
    assert failed["fct_activities"].status == "skipped"
    # The marts still hold the last good build: the season, without the bad session.
    assert (
        await rows(engine, "select count(*) from marts.fct_activities where athlete_id = :athlete")
        == marts_before
        == [(len(generate_season()),)]
    )
    # The bad row is kept for inspection in the quality schema.
    stored = await rows(
        engine,
        "select count(*) from quality.within_range_stg_activities_average_heart_rate_bpm__250__25",
    )
    assert stored == [(1,)]
