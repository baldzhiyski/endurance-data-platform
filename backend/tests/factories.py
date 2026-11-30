"""Builders for domain objects in tests. Only the fields a test cares about."""

from datetime import datetime

from endurance.domain.training import Activity


def make_activity(
    source_id: int,
    started_at: datetime,
    moving_seconds: int = 3600,
    sport: str = "run",
    distance_meters: float | None = None,
    elevation_gain: float | None = None,
    average_heart_rate_bpm: float | None = None,
) -> Activity:
    return Activity(
        source_id=source_id,
        sport=sport,
        started_at=started_at,
        moving_seconds=moving_seconds,
        average_speed_meters_per_second=None,
        average_heart_rate_bpm=average_heart_rate_bpm,
        maximum_heart_rate_bpm=None,
        minimum_heart_rate_bpm=None,
        distance_meters=distance_meters,
        elevation_gain=elevation_gain,
        elevation_loss=None,
    )
