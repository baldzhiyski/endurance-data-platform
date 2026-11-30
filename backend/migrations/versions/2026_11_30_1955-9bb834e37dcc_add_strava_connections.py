"""Add strava_connections: one encrypted Strava link per athlete

Revision ID: 9bb834e37dcc
Revises: fa14eadce9bc
Create Date: 2026-11-30 19:55:28.859813
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# Revision identifiers, used by Alembic to order the migrations.
revision: str = "9bb834e37dcc"
down_revision: str | Sequence[str] | None = "fa14eadce9bc"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "strava_connections",
        sa.Column("athlete_id", sa.Integer(), nullable=False),
        sa.Column("strava_athlete_id", sa.BigInteger(), nullable=False),
        sa.Column("access_token_encrypted", sa.String(length=512), nullable=False),
        sa.Column("refresh_token_encrypted", sa.String(length=512), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("scope", sa.String(length=200), nullable=False),
        sa.Column(
            "connected_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["athlete_id"],
            ["athletes.id"],
            name=op.f("fk_strava_connections_athlete_id_athletes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("athlete_id", name=op.f("pk_strava_connections")),
        sa.UniqueConstraint(
            "strava_athlete_id", name=op.f("uq_strava_connections_strava_athlete_id")
        ),
    )


def downgrade() -> None:
    op.drop_table("strava_connections")
