"""Translate Strava's activity JSON into the platform's ActivitySummary.

Strava's field names differ from ours, and Strava has no minimum heart rate
or elevation loss in its activity list. Example, shortened:

    Strava:  {"id": 123, "sport_type": "TrailRun", "start_date": "2026-11-28T06:31:00Z",
              "moving_time": 14700, "distance": 34512.0, "average_heartrate": 167.0,
              "max_heartrate": 188.0, "total_elevation_gain": 1682.0, ...}
    ours:    {"id": 123, "sport_type": "TrailRun", "start_date": "2026-11-28T06:31:00Z",
              "moving_time": 14700, "distance": 34512.0, "average_heart_rate": 167.0,
              "maximum_heart_rate": 188.0, "elevation_gain": 1682.0, ...}

Missing values stay missing (None): a strength session has no distance and a
run without a chest strap has no heart rate.
"""

from typing import Any

from endurance.domain.training import ActivitySummary


def to_summary(strava: dict[str, Any]) -> ActivitySummary:
    """One Strava activity as an ActivitySummary, ready for normalize_activity."""
    # Strava's sport_type is the precise kind ("TrailRun"); the older "type"
    # field lumps several together ("Run"). Fall back to it for old activities.
    sport = strava.get("sport_type") or strava.get("type") or ""
    return {
        "id": int(strava["id"]),
        "sport_type": str(sport),
        "start_date": str(strava["start_date"]),
        "moving_time": int(strava["moving_time"]),
        "distance": _number(strava.get("distance"), zero_is_missing=True),
        "average_speed": _number(strava.get("average_speed"), zero_is_missing=True),
        "average_heart_rate": _number(strava.get("average_heartrate")),
        "maximum_heart_rate": _number(strava.get("max_heartrate")),
        "minimum_heart_rate": None,
        "elevation_gain": _number(strava.get("total_elevation_gain")),
        "elevation_loss": None,
    }


def _number(value: object, zero_is_missing: bool = False) -> float | None:
    """A float, or None when Strava left the field out.

    Strava reports distance and speed as 0 for sessions without GPS, such as
    strength training. That means "not measured", so with zero_is_missing it
    becomes None. Elevation gain keeps its 0: a flat run really climbed 0 m.
    """
    if value is None:
        return None
    if not isinstance(value, int | float | str):
        raise ValueError(f"Expected a number from Strava, got {value!r}")
    number = float(value)
    return None if zero_is_missing and number == 0 else number
