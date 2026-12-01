"""Command-line tasks for the platform, built with Typer.

From backend/, with ENDURANCE_DATABASE_URL set and migrations applied:

    uv run python -m endurance.cli seed        land the demo year in raw, build activities
    uv run python -m endurance.cli transform   build the marts with dbt and run the quality checks
    uv run python -m endurance.cli rebuild     rebuild the activities table from the raw layer
    uv run python -m endurance.cli stats       count what is stored in each layer

Typer turns type hints into command-line options: `athlete_id: int = 1`
becomes `--athlete-id 1`, with --help generated from the docstrings.
"""

import asyncio
from pathlib import Path

import typer
from sqlalchemy import func, select
from sqlalchemy.exc import ProgrammingError

from endurance.api.dependencies import DEMO_ATHLETE_ID
from endurance.config import get_settings
from endurance.pipeline.ingest import IngestResult, forget, ingest, rebuild
from endurance.pipeline.transform import run_dbt
from endurance.sources.season import generate_season
from endurance.storage.crypto import TokenCipher
from endurance.storage.database import get_engine, session_scope
from endurance.storage.models import ActivityRow, AthleteRow, RawActivityPayload
from endurance.storage.repository import SqlActivityRepository

app = typer.Typer(help="Endurance Data Platform tasks.", no_args_is_help=True)


def _database_url() -> str:
    url = get_settings().database_url
    if not url:
        typer.echo("Set ENDURANCE_DATABASE_URL first (see compose.yaml).", err=True)
        raise typer.Exit(code=1)
    return url


@app.command()
def seed(athlete_id: int = DEMO_ATHLETE_ID, replace: bool = False) -> None:
    """Land the demo season in the raw layer and build its activities. Safe to repeat.

    --replace first deletes the stored demo data (raw, activities, cursor), for
    when the generator in sources/season.py has changed: otherwise activities
    the new season no longer has would stay behind.
    """
    try:
        result = asyncio.run(_seed(_database_url(), athlete_id, replace))
    except ProgrammingError as error:
        typer.echo(
            f"The tables are missing. Run `uv run alembic upgrade head` first.\n{error}", err=True
        )
        raise typer.Exit(code=1) from error
    typer.echo(_describe(result))


@app.command("rebuild")
def rebuild_activities(athlete_id: int = DEMO_ATHLETE_ID, source: str = "demo") -> None:
    """Delete one source's activities and rebuild them from the raw payloads."""
    result = asyncio.run(_rebuild(_database_url(), athlete_id, source))
    typer.echo(f"Rebuilt {result.saved} activities from raw ({result.rejected} rejected).")


@app.command()
def transform(select: str | None = None) -> None:
    """Build the marts with dbt and run every data quality check.

    A failed check stops the models after it, so the marts keep their last
    good data, and the command exits with code 1. Example output:
        ok    model  stg_activities
        FAIL  test   within_range_stg_activities_average_heart_rate_bpm__250__25  1 row
        skip  model  fct_activities
    """
    result = run_dbt(_database_url(), "build", select)
    for node in result.nodes:
        label = {"success": "ok", "pass": "ok", "fail": "FAIL", "skipped": "skip"}.get(
            node.status, node.status
        )
        rows = ""
        if node.status == "fail" and node.failures:
            rows = f"  {node.failures} row{'s' if node.failures != 1 else ''}"
        typer.echo(f"{label:<5} {node.kind:<6} {node.name}{rows}")
        if node.status == "error" and node.message:
            typer.echo(f"      {node.message}", err=True)
    if not result.ok:
        typer.echo("Failing rows are saved in the quality schema.", err=True)
        raise typer.Exit(code=1)
    models = sum(1 for n in result.nodes if n.kind == "model")
    tests = sum(1 for n in result.nodes if n.kind == "test")
    typer.echo(f"Built {models} models, {tests} checks passed.")


@app.command()
def stats() -> None:
    """Show how much is stored in each layer."""
    athletes, payloads, activities = asyncio.run(_stats(_database_url()))
    typer.echo(f"{athletes} athletes, {payloads} raw payloads, {activities} activities")


@app.command("generate-key")
def generate_key(env_file: str = ".env") -> None:
    """Create ENDURANCE_TOKEN_ENCRYPTION_KEY in the .env file, unless it already has one.

    The key is written straight into the file and never printed, so it does
    not end up in the terminal history or in a screenshot.
    """
    path = Path(env_file)
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if any(
        line.startswith("ENDURANCE_TOKEN_ENCRYPTION_KEY=") and line.strip().split("=", 1)[1]
        for line in text.splitlines()
    ):
        typer.echo(f"{path} already has a key. Replacing it would make stored tokens unreadable.")
        raise typer.Exit(code=1)
    lines = [
        line for line in text.splitlines() if not line.startswith("ENDURANCE_TOKEN_ENCRYPTION_KEY=")
    ]
    lines.append(f"ENDURANCE_TOKEN_ENCRYPTION_KEY={TokenCipher.generate_key()}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    typer.echo(f"Wrote a new encryption key to {path}.")


# Typer commands are plain functions; asyncio.run starts an event loop for the
# async database work and closes it when the work is done.


async def _seed(database_url: str, athlete_id: int, replace: bool) -> IngestResult:
    async for session in session_scope(database_url):
        await SqlActivityRepository(session).ensure_athlete(
            athlete_id, name="Demo athlete", timezone="Europe/Berlin"
        )
        if replace:
            await forget(session, athlete_id, "demo")
        result = await ingest(session, athlete_id, "demo", generate_season())
    await get_engine(database_url).dispose()
    return result


async def _rebuild(database_url: str, athlete_id: int, source: str) -> IngestResult:
    async for session in session_scope(database_url):
        result = await rebuild(session, athlete_id, source)
    await get_engine(database_url).dispose()
    return result


async def _stats(database_url: str) -> tuple[int, int, int]:
    async for session in session_scope(database_url):
        counts = [
            await session.scalar(select(func.count()).select_from(table)) or 0
            for table in (AthleteRow, RawActivityPayload, ActivityRow)
        ]
    await get_engine(database_url).dispose()
    return counts[0], counts[1], counts[2]


def _describe(result: IngestResult) -> str:
    """One line about an ingest, e.g.
    "Received 297: 0 new or changed, 297 unchanged. Saved 0 activities, rejected 0."
    """
    return (
        f"Received {result.received}: {result.landed} new or changed, "
        f"{result.unchanged} unchanged. Saved {result.saved} activities, "
        f"rejected {result.rejected}."
    )


if __name__ == "__main__":
    app()
