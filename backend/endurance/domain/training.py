import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import NotRequired, TypedDict

from endurance.domain.errors import InvalidActivityError

# Provider names that mean the same sport. Anything else keeps its own slug.
SPORT_ALIASES = {
    "Run": "run",
    "Trail Run": "trail_run",
    "TrailRun": "trail_run",
    "Outdoor run": "run",
    "Indoor Run": "run",
    "Ride": "ride",
    "Strength": "strength",
    "WeightTraining": "strength",
    "Swim": "swim",
}


@dataclass
class Activity:
    source_id: int
    sport: str
    started_at: datetime
    moving_seconds: int
    average_speed_meters_per_second: float | None
    average_heart_rate_bpm: float | None
    maximum_heart_rate_bpm: float | None
    minimum_heart_rate_bpm: float | None
    distance_meters: float | None
    elevation_gain: float | None
    elevation_loss: float | None


class ActivitySummary(TypedDict):
    id: int
    sport_type: str
    start_date: str
    moving_time: int
    average_speed: NotRequired[float | None]
    average_heart_rate: NotRequired[float | None]
    maximum_heart_rate: NotRequired[float | None]
    minimum_heart_rate: NotRequired[float | None]
    elevation_gain: NotRequired[float | None]
    elevation_loss: NotRequired[float | None]
    distance: NotRequired[float | None]


def sport_slug(name: str) -> str:
    """Turn a provider sport name into a snake_case slug.

    Known aliases win. "BackcountrySki" -> "backcountry_ski",
    "Stand Up Paddling" -> "stand_up_paddling", "HIIT" -> "hiit".
    Blank names become "other".
    """
    name = name.strip()
    if not name:
        return "other"
    if name in SPORT_ALIASES:
        return SPORT_ALIASES[name]
    name = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)  # "EBike" -> "E_Bike"
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)  # "trySki" -> "try_Ski"
    name = re.sub(r"[\s_-]+", "_", name)  # spaces, dashes, repeats -> one "_"
    return name.strip("_").lower()


def normalize_activity(summary: ActivitySummary) -> Activity:
    """Convert an ActivitySummary to an Activity with normalized fields."""

    sport = sport_slug(summary["sport_type"])

    try:
        started_at = datetime.fromisoformat(summary["start_date"])
    except ValueError as error:
        raise InvalidActivityError(f"Invalid start_date format: {summary['start_date']}") from error

    if started_at.tzinfo is None:
        raise InvalidActivityError(f"Naive datetime is not allowed: {summary['start_date']}")
    started_at = started_at.astimezone(UTC)

    moving_seconds = summary["moving_time"]
    if moving_seconds < 0:
        raise InvalidActivityError(f"Negative moving_time is not allowed: {moving_seconds}")

    average_speed_meters_per_second = summary.get("average_speed")
    if average_speed_meters_per_second is not None and average_speed_meters_per_second < 0:
        raise InvalidActivityError(
            f"Negative average_speed is not allowed: {average_speed_meters_per_second}"
        )

    average_heart_rate_bpm = summary.get("average_heart_rate")
    if average_heart_rate_bpm is not None and average_heart_rate_bpm < 0:
        raise InvalidActivityError(
            f"Negative average_heart_rate is not allowed: {average_heart_rate_bpm}"
        )

    maximum_heart_rate_bpm = summary.get("maximum_heart_rate")
    if maximum_heart_rate_bpm is not None and maximum_heart_rate_bpm < 0:
        raise InvalidActivityError(
            f"Negative maximum_heart_rate is not allowed: {maximum_heart_rate_bpm}"
        )

    minimum_heart_rate_bpm = summary.get("minimum_heart_rate")
    if minimum_heart_rate_bpm is not None and minimum_heart_rate_bpm < 0:
        raise InvalidActivityError(
            f"Negative minimum_heart_rate is not allowed: {minimum_heart_rate_bpm}"
        )

    distance_meters = summary.get("distance")
    if distance_meters is not None and distance_meters < 0:
        raise InvalidActivityError(f"Negative distance is not allowed: {distance_meters}")

    return Activity(
        source_id=summary["id"],
        sport=sport,
        started_at=started_at,
        moving_seconds=moving_seconds,
        average_speed_meters_per_second=average_speed_meters_per_second,
        average_heart_rate_bpm=average_heart_rate_bpm,
        maximum_heart_rate_bpm=maximum_heart_rate_bpm,
        minimum_heart_rate_bpm=minimum_heart_rate_bpm,
        elevation_gain=summary.get("elevation_gain"),
        elevation_loss=summary.get("elevation_loss"),
        distance_meters=distance_meters,
    )
