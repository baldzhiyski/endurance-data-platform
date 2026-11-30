"""Command-line tasks for the platform, built with Typer.

From backend/, with ENDURANCE_DATABASE_URL set and migrations applied:

    uv run python -m endurance.cli seed      load the 26-week demo season
    uv run python -m endurance.cli stats     count what is stored

Typer turns type hints into command-line options: `athlete_id: int = 1`
becomes `--athlete-id 1`, with --help generated from the docstrings.
"""

import typer
from sqlalchemy import func, select
from sqlalchemy.exc import ProgrammingError

from endurance.api.dependencies import DEMO_ATHLETE_ID
from endurance.config import get_settings
from endurance.sources.season import load_season_activities
from endurance.storage.database import session_scope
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
        for session in session_scope(_database_url()):
            repository = SqlActivityRepository(session)
            repository.ensure_athlete(athlete_id, name="Demo athlete", timezone="Europe/Berlin")
            written = repository.save_activities(athlete_id, "demo", load_season_activities())
    except ProgrammingError as error:
        typer.echo(
            f"The tables are missing. Run `uv run alembic upgrade head` first.\n{error}", err=True
        )
        raise typer.Exit(code=1) from error
    typer.echo(f"Saved {written} activities for athlete {athlete_id}.")


@app.command()
def stats() -> None:
    """Show how many athletes and activities are stored."""
    for session in session_scope(_database_url()):
        athletes = session.scalar(select(func.count()).select_from(AthleteRow))
        activities = session.scalar(select(func.count()).select_from(ActivityRow))
    typer.echo(f"{athletes} athletes, {activities} activities")


if __name__ == "__main__":
    app()
