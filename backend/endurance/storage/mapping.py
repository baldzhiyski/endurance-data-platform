"""Convert between table rows and domain activities, in both directions.

Keeping this in one place means the domain Activity and the ActivityRow table
can change independently; only these two functions need to know both.
"""

from datetime import UTC

from endurance.domain.training import Activity
from endurance.storage.models import ActivityRow


def to_row(activity: Activity, athlete_id: int, source: str) -> ActivityRow:
    """Prepare a domain activity for saving.

        to_row(run, athlete_id=1, source="demo")
        -> ActivityRow(athlete_id=1, source="demo", source_id=run.source_id, ...)
    The row's own id stays empty; the database assigns it on insert.
    """
    return ActivityRow(
        athlete_id=athlete_id,
        source=source,
        source_id=activity.source_id,
        sport=activity.sport,
        started_at=activity.started_at,
        moving_seconds=activity.moving_seconds,
        distance_meters=activity.distance_meters,
        average_speed_meters_per_second=activity.average_speed_meters_per_second,
        average_heart_rate_bpm=activity.average_heart_rate_bpm,
        maximum_heart_rate_bpm=activity.maximum_heart_rate_bpm,
        minimum_heart_rate_bpm=activity.minimum_heart_rate_bpm,
        elevation_gain=activity.elevation_gain,
        elevation_loss=activity.elevation_loss,
    )


def to_domain(row: ActivityRow) -> Activity:
    """Turn a stored row back into the Activity the report functions expect.

    PostgreSQL returns timestamps in the connection's timezone, for example
    2026-11-28 07:31+01:00. The domain always works in UTC, so the time is
    converted: 2026-11-28 06:31+00:00, the same instant.
    """
    return Activity(
        source_id=row.source_id,
        sport=row.sport,
        started_at=row.started_at.astimezone(UTC),
        moving_seconds=row.moving_seconds,
        average_speed_meters_per_second=row.average_speed_meters_per_second,
        average_heart_rate_bpm=row.average_heart_rate_bpm,
        maximum_heart_rate_bpm=row.maximum_heart_rate_bpm,
        minimum_heart_rate_bpm=row.minimum_heart_rate_bpm,
        distance_meters=row.distance_meters,
        elevation_gain=row.elevation_gain,
        elevation_loss=row.elevation_loss,
    )
