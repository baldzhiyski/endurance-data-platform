from datetime import UTC, datetime

import pytest

from endurance.domain import training


def test_normalization_preserves_missing_distance_and_converts_to_utc():
    summary = {
        "id": 42,
        "sport_type": "WeightTraining",
        "start_date": "2026-10-25T14:00:00+01:00",
        "moving_time": 1800,
        "distance": None,
    }

    activity = training.normalize_activity(summary)

    assert activity.source_id == 42
    assert activity.sport == "strength"
    assert activity.started_at == datetime(2026, 10, 25, 13, tzinfo=UTC)
    assert activity.started_at.tzinfo is UTC
    assert activity.moving_seconds == 1800
    assert activity.distance_meters is None


@pytest.mark.parametrize("source_sport", ["Trail Run", "TrailRun"])
def test_trail_run_retains_its_own_sport_bucket(source_sport):
    summary = {
        "id": 45,
        "sport_type": source_sport,
        "start_date": "2026-10-31T08:00:00Z",
        "moving_time": 7200,
        "distance": 16500.0,
    }

    assert training.normalize_activity(summary).sport == "trail_run"


@pytest.mark.parametrize(
    ("source_sport", "expected"),
    [
        ("Rowing", "rowing"),
        ("BackcountrySki", "backcountry_ski"),
        ("Stand Up Paddling", "stand_up_paddling"),
        ("EBikeRide", "e_bike_ride"),
        ("  Yoga ", "yoga"),
    ],
)
def test_unknown_sport_keeps_its_own_bucket(source_sport, expected):
    """Exercise 4: every sport is supported, not only the ones in the mapping."""
    summary = {
        "id": 43,
        "sport_type": source_sport,
        "start_date": "2026-10-25T18:00:00Z",
        "moving_time": 900,
        "distance": 0,
    }

    activity = training.normalize_activity(summary)

    assert (activity.sport, activity.moving_seconds, activity.distance_meters) == (expected, 900, 0)


@pytest.mark.parametrize("source_sport", ["", "   "])
def test_blank_sport_falls_back_to_other(source_sport):
    summary = {
        "id": 46,
        "sport_type": source_sport,
        "start_date": "2026-10-25T18:00:00Z",
        "moving_time": 600,
    }

    assert training.normalize_activity(summary).sport == "other"


@pytest.mark.parametrize(
    ("start_date", "moving_time", "distance"),
    [
        ("2026-10-25T13:00:00", 1800, None),
        ("invalid", 1800, None),
        ("2026-10-25T13:00:00Z", -1, None),
        ("2026-10-25T13:00:00Z", 1800, -1),
    ],
)
def test_rejects_invalid_time_or_measurements(start_date, moving_time, distance):
    summary = {
        "id": 44,
        "sport_type": "TrailRun",
        "start_date": start_date,
        "moving_time": moving_time,
        "distance": distance,
    }

    with pytest.raises(ValueError):
        training.normalize_activity(summary)
