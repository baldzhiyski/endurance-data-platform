"""Strava JSON -> ActivitySummary -> Activity, and token encryption. No network, no database."""

from datetime import UTC, datetime

import pytest

from endurance.domain.training import normalize_activity
from endurance.sources.strava.mapping import to_summary
from endurance.storage.crypto import TokenCipher, TokenDecryptionError

TRAIL_RACE = {
    "id": 12345678901,
    "name": "Autumn trail race",
    "type": "Run",
    "sport_type": "TrailRun",
    "start_date": "2026-11-28T06:31:00Z",
    "start_date_local": "2026-11-28T07:31:00Z",
    "moving_time": 14700,
    "elapsed_time": 15210,
    "distance": 34512.4,
    "average_speed": 2.348,
    "average_heartrate": 167.2,
    "max_heartrate": 188.0,
    "total_elevation_gain": 1682.0,
}

STRENGTH = {
    "id": 22,
    "sport_type": "WeightTraining",
    "start_date": "2026-11-26T17:05:00Z",
    "moving_time": 2700,
    "distance": 0.0,
    "average_speed": 0.0,
    "total_elevation_gain": 0,
}


def test_a_strava_run_becomes_the_same_activity_the_demo_would_produce():
    activity = normalize_activity(to_summary(TRAIL_RACE))

    assert activity.source_id == 12345678901
    assert activity.sport == "trail_run"
    assert activity.started_at == datetime(2026, 11, 28, 6, 31, tzinfo=UTC)
    assert activity.moving_seconds == 14700
    assert activity.distance_meters == 34512.4
    assert activity.average_heart_rate_bpm == 167.2
    assert activity.maximum_heart_rate_bpm == 188.0
    assert activity.elevation_gain == 1682.0
    # Strava's activity list has neither of these.
    assert activity.minimum_heart_rate_bpm is None
    assert activity.elevation_loss is None


def test_no_gps_means_no_distance_but_flat_means_zero_climb():
    activity = normalize_activity(to_summary(STRENGTH))

    assert activity.sport == "strength"
    assert activity.distance_meters is None
    assert activity.average_speed_meters_per_second is None
    assert activity.elevation_gain == 0.0
    assert activity.average_heart_rate_bpm is None


def test_old_activities_without_sport_type_fall_back_to_type():
    old = {**TRAIL_RACE, "sport_type": None, "type": "Ride"}

    assert normalize_activity(to_summary(old)).sport == "ride"


def test_tokens_round_trip_and_never_store_the_plain_text():
    cipher = TokenCipher(TokenCipher.generate_key())

    first = cipher.encrypt("refresh-abc")
    second = cipher.encrypt("refresh-abc")

    assert cipher.decrypt(first) == "refresh-abc"
    assert "refresh-abc" not in first
    assert first != second  # a fresh random nonce every time


def test_a_token_from_another_key_is_rejected():
    stored = TokenCipher(TokenCipher.generate_key()).encrypt("refresh-abc")

    with pytest.raises(TokenDecryptionError):
        TokenCipher(TokenCipher.generate_key()).decrypt(stored)
