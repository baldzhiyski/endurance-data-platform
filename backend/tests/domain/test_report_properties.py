"""Property-based tests: rules that must hold for ANY activities and timezone.

Hypothesis generates hundreds of random inputs per test and shrinks a failure
to the smallest example, which often finds edge cases (DST, month ends, leap
days, half-hour timezones) that hand-picked examples miss.
"""

from datetime import UTC, datetime
from itertools import pairwise
from zoneinfo import ZoneInfo

from hypothesis import given, settings
from hypothesis import strategies as st

from endurance.domain import reports
from tests.factories import make_activity

ZONES = ["UTC", "Europe/Berlin", "America/New_York", "Asia/Kolkata", "Pacific/Chatham"]

starts = st.datetimes(
    min_value=datetime(2024, 1, 1), max_value=datetime(2026, 12, 31), timezones=st.just(UTC)
)
activity_lists = st.lists(
    st.tuples(starts, st.integers(0, 20_000), st.sampled_from(["run", "ride", "rowing"])),
    max_size=30,
).map(
    lambda rows: [
        make_activity(index, start, seconds, sport)
        for index, (start, seconds, sport) in enumerate(rows)
    ]
)
zones = st.sampled_from(ZONES).map(ZoneInfo)
periods = st.sampled_from(["week", "month"])


@settings(max_examples=200, deadline=None)
@given(activities=activity_lists, zone=zones, period=periods)
def test_period_totals_add_up_to_the_activities(activities, zone, period):
    result = reports.summarize_periods(activities, zone, period)

    assert sum(p.moving_seconds for p in result) == sum(a.moving_seconds for a in activities)
    assert sorted(a.source_id for p in result for a in p.activities) == [
        a.source_id for a in activities
    ]


@settings(max_examples=200, deadline=None)
@given(activities=activity_lists, zone=zones, period=periods)
def test_periods_are_contiguous_and_contain_their_activities(activities, zone, period):
    result = reports.summarize_periods(activities, zone, period)

    for newer, older in pairwise(result):
        assert reports.previous_period_start(newer.start, period) == older.start
    for report in result:
        assert reports.period_start(report.end, period) == report.start
        for activity in report.activities:
            assert report.start <= reports.local_date(activity, zone) <= report.end


@settings(max_examples=200, deadline=None)
@given(activities=activity_lists, zone=zones)
def test_workload_ratio_is_never_negative_and_at_most_four(activities, zone):
    as_of = datetime(2026, 6, 1).date()

    ratio = reports.acute_chronic_ratio(activities, as_of, zone)

    # All of the 28-day load in the last 7 days gives the maximum: 4.0.
    assert ratio is None or 0 <= ratio <= 4.0 + 1e-9
