"""Command-line tasks for the platform, built with Typer.

From backend/, with ENDURANCE_DATABASE_URL set and migrations applied:

    uv run python -m endurance.cli seed      load the 26-week demo season
    uv run python -m endurance.cli stats     count what is stored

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
from endurance.sources.season import load_season_activities
from endurance.storage.crypto import TokenCipher
from endurance.storage.database import get_engine, session_scope
from endurance.storage.models import ActivityRow, AthleteRow
from endurance.storage.repository import SqlActivityRepository

app = typer.Typer(help="Endurance Data Platform tasks.", no_args_is_help=True)


def _database_url() -> str:
    url = get_settings().database_url
    if not url:
        typer.echo("Set ENDURANCE_DATABASE_URL first (see compose.yaml).", err=True)
        raise typer.Exit(code=1)
    return url


@app.command()
def seed(athlete_id: int = DEMO_ATHLETE_ID) -> None:
    """Store the demo season for an athlete. Safe to run again: it updates, never duplicates."""
    try:
        written = asyncio.run(_seed(_database_url(), athlete_id))
    except ProgrammingError as error:
        typer.echo(
            f"The tables are missing. Run `uv run alembic upgrade head` first.\n{error}", err=True
        )
        raise typer.Exit(code=1) from error
    typer.echo(f"Saved {written} activities for athlete {athlete_id}.")


@app.command()
def stats() -> None:
    """Show how many athletes and activities are stored."""
    athletes, activities = asyncio.run(_stats(_database_url()))
    typer.echo(f"{athletes} athletes, {activities} activities")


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


async def _seed(database_url: str, athlete_id: int) -> int:
    async for session in session_scope(database_url):
        repository = SqlActivityRepository(session)
        await repository.ensure_athlete(athlete_id, name="Demo athlete", timezone="Europe/Berlin")
        written = await repository.save_activities(athlete_id, "demo", load_season_activities())
    await get_engine(database_url).dispose()
    return written


async def _stats(database_url: str) -> tuple[int, int]:
    async for session in session_scope(database_url):
        athletes = await session.scalar(select(func.count()).select_from(AthleteRow)) or 0
        activities = await session.scalar(select(func.count()).select_from(ActivityRow)) or 0
    await get_engine(database_url).dispose()
    return athletes, activities


if __name__ == "__main__":
    app()
