"""How Alembic connects to the database and finds the tables it should manage.

Alembic compares Base.metadata (the models in endurance/storage/models.py)
with the database to write new migrations, and runs the files in versions/
to change the schema. Usage from backend/, with the database running:

    uv run alembic upgrade head                  apply every migration
    uv run alembic downgrade -1                  undo the newest one
    uv run alembic revision --autogenerate -m "add athlete weight"
"""

import logging

from alembic import context
from sqlalchemy import Connection, create_engine

from endurance.config import get_settings
from endurance.storage.models import Base

logging.basicConfig(format="%(levelname)-5.5s [%(name)s] %(message)s", level=logging.WARNING)
logging.getLogger("alembic").setLevel(logging.INFO)

target_metadata = Base.metadata


def database_url() -> str:
    url = get_settings().database_url
    if not url:
        raise SystemExit(
            "Set ENDURANCE_DATABASE_URL first, for example\n"
            "  postgresql+psycopg://endurance:endurance@127.0.0.1:5432/endurance"
        )
    return url


def run_migrations_offline() -> None:
    """Print the SQL instead of running it (alembic upgrade head --sql)."""
    context.configure(url=database_url(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Connect and change the schema, all migrations in one transaction.

    Tests pass their own connection in config.attributes["connection"], so the
    migrations run against the test database without any environment variable.
    """
    given = context.config.attributes.get("connection")
    if given is not None:
        _run(given)
        return
    engine = create_engine(database_url())
    with engine.connect() as connection:
        _run(connection)
    engine.dispose()


# Schemas Alembic manages. dbt owns staging, marts and quality (see backend/dbt);
# without this filter autogenerate would offer to drop dbt's tables.
MANAGED_SCHEMAS = {None, "public", "raw"}


def include_name(name: str | None, type_: str, parent_names: object) -> bool:
    if type_ == "schema":
        return name in MANAGED_SCHEMAS
    return True


def _run(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        include_schemas=True,
        include_name=include_name,
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
