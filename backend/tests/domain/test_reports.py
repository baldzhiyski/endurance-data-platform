"""Spec for slice 2, tasks 2.2-2.6: endurance/domain/reports.py.

Names and fields the tests expect:

    Period = Literal["week", "month"]

    period_start(day: date, period: Period) -> date
        week: the Monday of that week. month: the first day of that month.

    SportTotals (frozen dataclass)
        sessions: int
        moving_seconds: int                       all activities
        distance_meters: float | None             sum of known values; None if none known
        elevation_gain_meters: float | None       sum of known values; None if none known
        average_speed_meters_per_second: float | None
            total distance / moving seconds, both over activities WITH a distance;
            None if no activity has a distance
        pace_seconds_per_km: float | None         from the same activities; None if distance is 0
        average_heart_rate_bpm: float | None      weighted by moving seconds, over activities
                                                  WITH a heart rate; None if none has one

    summarize_sport(activities: Sequence[Activity]) -> SportTotals

    PeriodReport (frozen dataclass)
        period: Period
        start: date                               first day
        end: date                                 last day, inclusive
        totals_by_sport: dict[str, SportTotals]
        activities: tuple[Activity, ...]          newest first, ties by ascending source_id

    summarize_periods(activities, reporting_timezone: ZoneInfo, period: Period)
        -> list[PeriodReport]
        Newest period first. Every period from the oldest to the newest activity,
        including empty ones: a rest week is information, not a gap. Local start
        date decides the period.

    Trend (frozen dataclass)
        start: date
        moving_seconds: int                       all sports
        change_from_previous: float | None        0.25 means +25 %; None for the oldest
                                                  period or when the previous one is 0
        rolling_average_seconds: float            this and up to window-1 older periods

    training_trend(reports: Sequence[PeriodReport], window: int = 4) -> list[Trend]
        Same order as the input (newest first).

    acute_chronic_ratio(activities, as_of: date, reporting_timezone: ZoneInfo)
        -> float | None
        acute = moving seconds on local days as_of-6 .. as_of
        chronic = moving seconds on local days as_of-27 .. as_of, divided by 4
        acute / chronic; None if chronic is 0. Activities after as_of are ignored.
"""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from endurance.domain import reports
from tests.factories import make_activity

BERLIN = ZoneInfo("Europe/Berlin")


def utc(year: int, month: int, day: int, hour: int = 12, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=UTC)


# 2.2 Periods ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("day", "period", "expected"),
    [
        (date(2026, 11, 1), "week", date(2026, 10, 26)),
        (date(2026, 10, 26), "week", date(2026, 10, 26)),
        (date(2026, 11, 1), "month", date(2026, 11, 1)),
        (date(2024, 2, 29), "month", date(2024, 2, 1)),
    ],
)
def test_period_start(day, period, expected):
    assert reports.period_start(day, period) == expected


def test_weekly_periods_include_empty_weeks_newest_first():
    older = make_activity(1, utc(2026, 10, 6))
    newer = make_activity(2, utc(2026, 10, 20))

    periods = reports.summarize_periods([older, newer], ZoneInfo("UTC"), "week")

    assert [(p.start, p.end) for p in periods] == [
        (date(2026, 10, 19), date(2026, 10, 25)),
        (date(2026, 10, 12), date(2026, 10, 18)),
        (date(2026, 10, 5), date(2026, 10, 11)),
    ]
    assert all(p.period == "week" for p in periods)
    assert periods[1].totals_by_sport == {}
    assert periods[1].activities == ()


def test_monthly_periods_cross_the_year_and_know_their_last_day():
    december = make_activity(1, utc(2026, 12, 15))
    february = make_activity(2, utc(2027, 2, 3))

    periods = reports.summarize_periods([december, february], ZoneInfo("UTC"), "month")

    assert [(p.start, p.end) for p in periods] == [
        (date(2027, 2, 1), date(2027, 2, 28)),
        (date(2027, 1, 1), date(2027, 1, 31)),
        (date(2026, 12, 1), date(2026, 12, 31)),
    ]


def test_month_uses_the_local_date():
    # 23:30 UTC on 31 October is 00:30 on 1 November in Berlin.
    late = make_activity(1, utc(2026, 10, 31, 23, 30))

    berlin = reports.summarize_periods([late], BERLIN, "month")
    in_utc = reports.summarize_periods([late], ZoneInfo("UTC"), "month")

    assert berlin[0].start == date(2026, 11, 1)
    assert in_utc[0].start == date(2026, 10, 1)


def test_period_activities_are_newest_first_with_ties_by_id():
    same_time = utc(2026, 10, 20, 7)
    activities = [
        make_activity(3, same_time),
        make_activity(1, utc(2026, 10, 21)),
        make_activity(2, same_time),
    ]

    (week,) = reports.summarize_periods(activities, ZoneInfo("UTC"), "week")

    assert [a.source_id for a in week.activities] == [1, 2, 3]


def test_no_activities_give_no_periods():
    assert reports.summarize_periods([], BERLIN, "month") == []


def test_demo_months_in_berlin(demo):
    november, october = reports.summarize_periods(demo, BERLIN, "month")

    assert (november.start, november.end) == (date(2026, 11, 1), date(2026, 11, 30))
    assert [a.source_id for a in november.activities] == [10]
    assert sum(t.moving_seconds for t in october.totals_by_sport.values()) == 38400


def test_week_boundary_on_the_daylight_saving_night():
    """Berlin left summer time on 25 Oct 2026. 23:30 UTC that day is already
    00:30 on Monday 26 Oct in Berlin, so it opens the next week."""
    boundary = make_activity(1, utc(2026, 10, 25, 23, 30), 1800, distance_meters=5100.0)
    previous = make_activity(2, utc(2026, 10, 25, 22, 30), 5100, sport="ride")
    same_start = make_activity(3, utc(2026, 10, 25, 23, 30), 1500)
    strength = make_activity(4, utc(2026, 10, 28, 17, 15), 2400, sport="strength")

    newer, older = reports.summarize_periods(
        [previous, same_start, boundary, strength], BERLIN, "week"
    )

    assert (newer.start, older.start) == (date(2026, 10, 26), date(2026, 10, 19))
    assert {sport: t.moving_seconds for sport, t in newer.totals_by_sport.items()} == {
        "run": 3300,
        "strength": 2400,
    }
    assert [a.source_id for a in newer.activities] == [4, 1, 3]
    assert older.activities == (previous,)


def test_reporting_timezone_changes_the_week_of_the_same_activity():
    activity = make_activity(1, utc(2026, 10, 25, 23, 30))

    (in_utc,) = reports.summarize_periods([activity], ZoneInfo("UTC"), "week")
    (in_berlin,) = reports.summarize_periods([activity], BERLIN, "week")

    assert in_utc.start == date(2026, 10, 19)
    assert in_berlin.start == date(2026, 10, 26)


# 2.3 Totals and 2.4 derived metrics -----------------------------------------


def test_totals_ignore_missing_values_instead_of_counting_zero():
    with_distance = make_activity(
        1, utc(2026, 10, 20), 3000, distance_meters=10000.0, elevation_gain=120.0
    )
    without_distance = make_activity(2, utc(2026, 10, 21), 3600)

    totals = reports.summarize_sport([with_distance, without_distance])

    assert totals.sessions == 2
    assert totals.moving_seconds == 6600
    assert totals.distance_meters == 10000.0
    assert totals.elevation_gain_meters == 120.0
    # Only the session with a distance counts towards speed and pace.
    assert totals.average_speed_meters_per_second == pytest.approx(10000 / 3000)
    assert totals.pace_seconds_per_km == pytest.approx(300.0)


def test_totals_without_any_distance_or_heart_rate_stay_unknown():
    strength = make_activity(1, utc(2026, 10, 20), 2400, sport="strength")

    totals = reports.summarize_sport([strength])

    assert totals.distance_meters is None
    assert totals.elevation_gain_meters is None
    assert totals.average_speed_meters_per_second is None
    assert totals.pace_seconds_per_km is None
    assert totals.average_heart_rate_bpm is None


def test_zero_distance_has_speed_but_no_pace():
    treadmill_glitch = make_activity(1, utc(2026, 10, 20), 900, distance_meters=0.0)

    totals = reports.summarize_sport([treadmill_glitch])

    assert totals.average_speed_meters_per_second == 0.0
    assert totals.pace_seconds_per_km is None


def test_heart_rate_is_weighted_by_duration():
    long_easy = make_activity(1, utc(2026, 10, 20), 3600, average_heart_rate_bpm=150.0)
    short_hard = make_activity(2, utc(2026, 10, 21), 1800, average_heart_rate_bpm=120.0)
    no_strap = make_activity(3, utc(2026, 10, 22), 1200)

    totals = reports.summarize_sport([long_easy, short_hard, no_strap])

    assert totals.average_heart_rate_bpm == pytest.approx(140.0)


def test_demo_week_totals_by_sport(demo):
    newest = reports.summarize_periods(demo, BERLIN, "week")[0]
    totals = newest.totals_by_sport

    assert set(totals) == {"run", "trail_run", "strength"}
    assert (totals["run"].sessions, totals["run"].moving_seconds) == (2, 3300)
    assert totals["run"].distance_meters == pytest.approx(9300.0)
    assert totals["run"].pace_seconds_per_km == pytest.approx(3300 / 9.3)
    assert totals["trail_run"].elevation_gain_meters == pytest.approx(200.0)
    assert totals["strength"].distance_meters is None


# 2.5 Trends -----------------------------------------------------------------


def test_demo_weekly_trend(demo):
    weeks = reports.summarize_periods(demo, BERLIN, "week")

    trend = reports.training_trend(weeks)

    assert [t.start for t in trend] == [w.start for w in weeks]
    assert [t.moving_seconds for t in trend] == [12900, 7800, 10800, 8400]
    assert trend[0].change_from_previous == pytest.approx((12900 - 7800) / 7800)
    assert trend[1].change_from_previous == pytest.approx((7800 - 10800) / 10800)
    assert trend[-1].change_from_previous is None
    assert [t.rolling_average_seconds for t in trend] == pytest.approx(
        [9975.0, 9000.0, 9600.0, 8400.0]
    )


def test_trend_after_a_rest_period_has_no_percentage_change():
    activities = [make_activity(1, utc(2026, 10, 6)), make_activity(2, utc(2026, 10, 20))]
    weeks = reports.summarize_periods(activities, ZoneInfo("UTC"), "week")

    trend = reports.training_trend(weeks, window=2)

    assert trend[0].change_from_previous is None  # previous week was 0 s
    assert trend[1].change_from_previous == pytest.approx(-1.0)
    assert [t.rolling_average_seconds for t in trend] == pytest.approx([1800.0, 1800.0, 3600.0])


# 2.6 Acute:chronic workload ratio -------------------------------------------


def test_demo_workload_ratio(demo):
    ratio = reports.acute_chronic_ratio(demo, date(2026, 11, 1), BERLIN)

    assert ratio == pytest.approx(12900 / (39900 / 4))


def test_workload_ignores_activities_after_the_reference_day():
    as_of = date(2026, 10, 20)
    within = make_activity(1, utc(2026, 10, 20, 8), 3600)
    future = make_activity(2, utc(2026, 10, 21, 8), 7200)

    ratio = reports.acute_chronic_ratio([within, future], as_of, ZoneInfo("UTC"))

    assert ratio == pytest.approx(3600 / (3600 / 4))


def test_workload_window_edges():
    as_of = date(2026, 10, 28)
    first_acute_day = make_activity(1, utc(2026, 10, 22), 1000)  # as_of - 6
    last_chronic_day = make_activity(2, utc(2026, 10, 1), 3000)  # as_of - 27
    too_old = make_activity(3, utc(2026, 9, 30), 99999)  # as_of - 28

    ratio = reports.acute_chronic_ratio(
        [first_acute_day, last_chronic_day, too_old], as_of, ZoneInfo("UTC")
    )

    assert as_of - timedelta(days=27) == date(2026, 10, 1)
    assert ratio == pytest.approx(1000 / (4000 / 4))


def test_workload_without_history_is_unknown():
    assert reports.acute_chronic_ratio([], date(2026, 11, 1), BERLIN) is None


# Workload history -----------------------------------------------------------


def test_workload_history_matches_the_single_day_ratio(demo):
    history = reports.workload_history(demo, date(2026, 10, 5), date(2026, 11, 1), BERLIN)

    assert len(history) == 28
    assert [point.day for point in history][:2] == [date(2026, 10, 5), date(2026, 10, 6)]
    # Same formula as the single-day function, so the values match exactly.
    assert [point.ratio for point in history] == [
        reports.acute_chronic_ratio(demo, point.day, BERLIN) for point in history
    ]
    last = history[-1]
    assert (last.acute_seconds, last.chronic_weekly_seconds) == (12900, 39900 / 4)


def test_workload_history_before_any_training_has_no_ratio():
    run = make_activity(1, utc(2026, 10, 20), 3600)

    history = reports.workload_history(
        [run], date(2026, 10, 18), date(2026, 10, 20), ZoneInfo("UTC")
    )

    assert [point.ratio for point in history] == [None, None, pytest.approx(4.0)]
    assert [point.acute_seconds for point in history] == [0, 0, 3600]
