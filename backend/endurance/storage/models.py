"""Database tables, written as typed SQLAlchemy 2.0 models.

These classes describe how data is stored, not how training works. They are
separate from the domain Activity on purpose, as entities are from DTOs in
Java: a column can be renamed or indexed without touching a report function.

Example rows:
    athletes:   id=1, name="Demo athlete", timezone="Europe/Berlin"
    activities: id=1, athlete_id=1, source="demo", source_id=1042, sport="trail_run",
                started_at=2026-11-28 06:31:00+00, moving_seconds=14700, ...
    raw.activity_payloads: id=1, athlete_id=1, source="strava", source_id=1042,
                payload={"id": 1042, "sport_type": "TrailRun", ...}, payload_sha256="9f2c..."
"""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    MetaData,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Parent of every table. Alembic reads Base.metadata to plan migrations.

    The naming convention gives every key and constraint a predictable name,
    for example fk_activities_athlete_id_athletes. Without it PostgreSQL
    invents names, and a later migration cannot reliably drop or rename them.
    """

    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
        }
    )


class AthleteRow(Base):
    __tablename__ = "athletes"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    timezone: Mapped[str] = mapped_column(String(64), default="Europe/Berlin")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ActivityRow(Base):
    __tablename__ = "activities"
    __table_args__ = (
        # One provider activity is stored once per athlete. Importing the same
        # Strava activity twice therefore updates it instead of adding a copy.
        UniqueConstraint("athlete_id", "source", "source_id", name="uq_activity_source"),
        # Reports always ask "this athlete's activities between two dates".
        Index("ix_activities_athlete_started", "athlete_id", "started_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    athlete_id: Mapped[int] = mapped_column(ForeignKey("athletes.id", ondelete="CASCADE"))
    source: Mapped[str] = mapped_column(String(32))  # "demo" or "strava"
    source_id: Mapped[int] = mapped_column(BigInteger)  # the provider's own activity id
    sport: Mapped[str] = mapped_column(String(64))
    # timezone=True stores an instant (PostgreSQL timestamptz), never a local clock time.
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    moving_seconds: Mapped[int]
    distance_meters: Mapped[float | None]
    average_speed_meters_per_second: Mapped[float | None]
    average_heart_rate_bpm: Mapped[float | None]
    maximum_heart_rate_bpm: Mapped[float | None]
    minimum_heart_rate_bpm: Mapped[float | None]
    elevation_gain: Mapped[float | None]
    elevation_loss: Mapped[float | None]


class StravaConnectionRow(Base):
    """An athlete's link to their Strava account. One per athlete.

    The tokens are stored encrypted (see storage/crypto.py); the columns hold
    ciphertext such as "gAAAAABn...", never the token itself.
    """

    __tablename__ = "strava_connections"

    athlete_id: Mapped[int] = mapped_column(
        ForeignKey("athletes.id", ondelete="CASCADE"), primary_key=True
    )
    strava_athlete_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    access_token_encrypted: Mapped[str] = mapped_column(String(512))
    refresh_token_encrypted: Mapped[str] = mapped_column(String(512))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    scope: Mapped[str] = mapped_column(String(200))
    connected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class RawActivityPayload(Base):
    """The raw layer: every activity payload exactly as the provider sent it.

    Rows are only ever added. A trigger in the database rejects UPDATE (see the
    migration that creates this table), so what we received can always be
    checked and the activities table can be rebuilt from it.

    An edit at the provider arrives as a new row with a new hash; the newest
    row (highest id) is the current version. Receiving an unchanged payload
    again adds nothing, because of the unique constraint below.
        id=1  source_id=1042  name "Morning run"   sha256 "9f2c..."
        id=7  source_id=1042  name "Trail race"    sha256 "41ab..."   <- current
    """

    __tablename__ = "activity_payloads"
    __table_args__ = (
        UniqueConstraint(
            "athlete_id", "source", "source_id", "payload_sha256", name="uq_raw_payload_version"
        ),
        # Finding the newest version of each activity: per activity, highest id.
        Index("ix_raw_payloads_activity", "athlete_id", "source", "source_id", "id"),
        {"schema": "raw"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    # CASCADE: deleting an athlete deletes everything received for them.
    athlete_id: Mapped[int] = mapped_column(ForeignKey("athletes.id", ondelete="CASCADE"))
    source: Mapped[str] = mapped_column(String(32))
    source_id: Mapped[int] = mapped_column(BigInteger)
    # Which payload shape this is, so a parser can tell old formats from new.
    schema_version: Mapped[int] = mapped_column(SmallInteger)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    payload_sha256: Mapped[str] = mapped_column(String(64))
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class IngestionCursor(Base):
    """How far ingestion has got, per athlete and source.

    high_watermark is the start time of the newest activity received so far.
    The next Strava sync asks only for activities from shortly before it,
    instead of the whole history again. Example:
        athlete_id=1, source="strava", high_watermark=2026-11-28 06:31+00
        -> next sync asks Strava for activities after 2026-11-25 06:31
    """

    __tablename__ = "ingestion_cursors"

    athlete_id: Mapped[int] = mapped_column(
        ForeignKey("athletes.id", ondelete="CASCADE"), primary_key=True
    )
    source: Mapped[str] = mapped_column(String(32), primary_key=True)
    high_watermark: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
