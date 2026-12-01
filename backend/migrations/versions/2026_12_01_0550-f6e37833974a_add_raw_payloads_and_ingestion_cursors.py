"""Add the raw layer (raw.activity_payloads) and ingestion_cursors

raw.activity_payloads is append-only: a trigger rejects every UPDATE, so a
stored payload is exactly what the provider sent. DELETE stays allowed,
because disconnecting Strava must remove that athlete's data.

Revision ID: f6e37833974a
Revises: 9bb834e37dcc
Create Date: 2026-12-01 05:50:21.702538
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# Revision identifiers, used by Alembic to order the migrations.
revision: str = "f6e37833974a"
down_revision: str | Sequence[str] | None = "9bb834e37dcc"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Runs before each UPDATE on a raw row and stops it with an error, e.g.
#   UPDATE raw.activity_payloads SET payload = '{}' WHERE id = 7
#   -> ERROR: raw.activity_payloads is append-only (row 7): land a new version instead
REJECT_UPDATE = """
CREATE FUNCTION raw.reject_update() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% is append-only (row %): land a new version instead',
        TG_TABLE_SCHEMA || '.' || TG_TABLE_NAME, OLD.id;
END
$$;
CREATE TRIGGER activity_payloads_append_only
    BEFORE UPDATE ON raw.activity_payloads
    FOR EACH ROW EXECUTE FUNCTION raw.reject_update();
"""


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS raw")
    op.create_table(
        "ingestion_cursors",
        sa.Column("athlete_id", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("high_watermark", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["athlete_id"],
            ["athletes.id"],
            name=op.f("fk_ingestion_cursors_athlete_id_athletes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("athlete_id", "source", name=op.f("pk_ingestion_cursors")),
    )
    op.create_table(
        "activity_payloads",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("athlete_id", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("source_id", sa.BigInteger(), nullable=False),
        sa.Column("schema_version", sa.SmallInteger(), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("payload_sha256", sa.String(length=64), nullable=False),
        sa.Column(
            "ingested_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["athlete_id"],
            ["athletes.id"],
            name=op.f("fk_activity_payloads_athlete_id_athletes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_activity_payloads")),
        sa.UniqueConstraint(
            "athlete_id", "source", "source_id", "payload_sha256", name="uq_raw_payload_version"
        ),
        schema="raw",
    )
    op.create_index(
        "ix_raw_payloads_activity",
        "activity_payloads",
        ["athlete_id", "source", "source_id", "id"],
        unique=False,
        schema="raw",
    )
    op.execute(REJECT_UPDATE)


def downgrade() -> None:
    op.execute("DROP TRIGGER activity_payloads_append_only ON raw.activity_payloads")
    op.drop_index("ix_raw_payloads_activity", table_name="activity_payloads", schema="raw")
    op.drop_table("activity_payloads", schema="raw")
    op.drop_table("ingestion_cursors")
    op.execute("DROP FUNCTION raw.reject_update()")
    op.execute("DROP SCHEMA raw")
