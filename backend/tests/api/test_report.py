"""Spec for slice 2, task 2.7: report and activity endpoints.

GET /api/demo/report?period=week|month&start=YYYY-MM-DD&end=YYYY-MM-DD&timezone=...
    period defaults to "week"; start and end are optional and inclusive local dates.
    Workload is computed from ALL activities up to as_of (chronic load needs the
    28 days before `start`). as_of is `end` if given, else the newest activity's
    local date. workload is null when there are no activities.

GET /api/demo/activities/{source_id}
    One activity in the ActivityOut shape, or 404.

The JSON keys below are the contract the dashboard is built against.
"""

from datetime import UTC, datetime

import pytest

REPORT_KEYS = {"source", "timezone", "period", "workload", "load", "periods"}
LOAD_KEYS = {"day", "acute_seconds", "chronic_weekly_seconds", "ratio"}
WORKLOAD_KEYS = {"as_of", "acute_chronic_ratio"}
PERIOD_KEYS = {
    "start",
    "end",
    "moving_seconds",
    "change_from_previous",
    "rolling_average_seconds",
    "sports",
    "activities",
}
SPORT_KEYS = {
    "sport",
    "sessions",
    "moving_seconds",
    "distance_meters",
    "elevation_gain_meters",
    "average_speed_meters_per_second",
    "pace_seconds_per_km",
    "average_heart_rate_bpm",
}


def test_weekly_report_contract_and_values(client):
    response = client.get("/api/demo/report")

    assert response.status_code == 200, response.text
    report = response.json()
    assert set(report) == REPORT_KEYS
    assert (report["source"], report["timezone"], report["period"]) == (
        "synthetic",
        "Europe/Berlin",
        "week",
    )
    assert report["workload"] == {
        "as_of": "2026-11-01",
        "acute_chronic_ratio": pytest.approx(12900 / (39900 / 4)),
    }

    # Daily load from the oldest week's Monday (5 Oct) to as_of (1 Nov): 28 days.
    assert len(report["load"]) == 28
    assert all(set(point) == LOAD_KEYS for point in report["load"])
    assert report["load"][-1]["ratio"] == pytest.approx(report["workload"]["acute_chronic_ratio"])

    newest = report["periods"][0]
    assert set(newest) == PERIOD_KEYS
    assert len(report["periods"]) == 4
    assert (newest["start"], newest["end"]) == ("2026-10-26", "2026-11-01")
    assert newest["moving_seconds"] == 12900
    assert newest["change_from_previous"] == pytest.approx((12900 - 7800) / 7800)
    assert newest["rolling_average_seconds"] == pytest.approx(9975.0)
    assert [a["source_id"] for a in newest["activities"]] == [10, 9, 8, 7]
    assert report["periods"][-1]["change_from_previous"] is None

    # Sports: largest training time first.
    sports = newest["sports"]
    assert all(set(s) == SPORT_KEYS for s in sports)
    assert [s["sport"] for s in sports] == ["trail_run", "run", "strength"]
    run = sports[1]
    assert (run["sessions"], run["moving_seconds"]) == (2, 3300)
    assert run["distance_meters"] == pytest.approx(9300.0)
    assert sports[2]["pace_seconds_per_km"] is None


def test_monthly_report(client):
    report = client.get("/api/demo/report", params={"period": "month"}).json()

    assert report["period"] == "month"
    assert [(p["start"], p["end"]) for p in report["periods"]] == [
        ("2026-11-01", "2026-11-30"),
        ("2026-10-01", "2026-10-31"),
    ]
    assert [p["moving_seconds"] for p in report["periods"]] == [1500, 38400]
    assert report["periods"][0]["change_from_previous"] == pytest.approx(-0.9609375)


def test_date_range_filters_periods_but_not_workload_history(client):
    params = {"start": "2026-10-12", "end": "2026-10-25"}
    report = client.get("/api/demo/report", params=params).json()

    assert [p["start"] for p in report["periods"]] == ["2026-10-19", "2026-10-12"]
    assert [p["moving_seconds"] for p in report["periods"]] == [7800, 10800]
    # Acute: 19-25 Oct = 7800 s. Chronic: 28-Sep..25-Oct = 27000 s / 4.
    assert report["workload"] == {
        "as_of": "2026-10-25",
        "acute_chronic_ratio": pytest.approx(7800 / (27000 / 4)),
    }


def test_range_without_activities_returns_empty_periods(client):
    params = {"start": "2027-01-01", "end": "2027-01-31"}
    report = client.get("/api/demo/report", params=params).json()

    assert report["periods"] == []
    assert report["load"] == []


@pytest.mark.parametrize(
    "params",
    [
        {"period": "year"},
        {"start": "2026-13-01"},
        {"start": "2026-10-25", "end": "2026-10-12"},
        {"timezone": "Atlantis/Underwater"},
    ],
)
def test_invalid_report_queries_are_client_errors(client, params):
    response = client.get("/api/demo/report", params=params)

    assert response.status_code == 422, response.text


def test_end_before_start_explains_itself(client):
    params = {"start": "2026-10-25", "end": "2026-10-12"}
    detail = client.get("/api/demo/report", params=params).json()["detail"]

    assert "start" in str(detail) and "end" in str(detail)


def test_single_activity(client):
    response = client.get("/api/demo/activities/9")

    assert response.status_code == 200, response.text
    activity = response.json()
    assert activity["sport"] == "trail_run"
    assert datetime.fromisoformat(activity["started_at"]) == datetime(2026, 10, 31, 8, tzinfo=UTC)
    assert activity["distance_meters"] == 16500.0


def test_unknown_activity_is_not_found(client):
    response = client.get("/api/demo/activities/999")

    assert response.status_code == 404
    assert "999" in response.json()["detail"]
