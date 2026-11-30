"""Create the athletes and activities tables.

Revision ID: fa14eadce9bc
Revises:
Create Date: 2026-11-30 12:08:27.072795

The first migration: the schema of endurance/storage/models.py as it was in
slice 3. Later changes go into new files; this one is never edited again once
it has run anywhere.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# Revision identifiers, used by Alembic to order the migrations.
revision: str = "fa14eadce9bc"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "athletes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_athletes")),
    )
    op.create_table(
        "activities",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("athlete_id", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("source_id", sa.BigInteger(), nullable=False),
        sa.Column("sport", sa.String(length=64), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("moving_seconds", sa.Integer(), nullable=False),
        sa.Column("distance_meters", sa.Double(), nullable=True),
        sa.Column("average_speed_meters_per_second", sa.Double(), nullable=True),
        sa.Column("average_heart_rate_bpm", sa.Double(), nullable=True),
        sa.Column("maximum_heart_rate_bpm", sa.Double(), nullable=True),
        sa.Column("minimum_heart_rate_bpm", sa.Double(), nullable=True),
        sa.Column("elevation_gain", sa.Double(), nullable=True),
        sa.Column("elevation_loss", sa.Double(), nullable=True),
        sa.ForeignKeyConstraint(
            ["athlete_id"],
            ["athletes.id"],
            name=op.f("fk_activities_athlete_id_athletes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_activities")),
        sa.UniqueConstraint("athlete_id", "source", "source_id", name="uq_activity_source"),
    )
    op.create_index(
        "ix_activities_athlete_started", "activities", ["athlete_id", "started_at"], unique=False
    )


def downgrade() -> None:
    # Reverse order: the index and the table with the foreign key go first.
    op.drop_index("ix_activities_athlete_started", table_name="activities")
    op.drop_table("activities")
    op.drop_table("athletes")
