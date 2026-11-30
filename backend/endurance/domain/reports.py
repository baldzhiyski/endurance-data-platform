"""Training reports built from normalized activities.

Covers weekly and monthly periods, totals per sport, speed, pace, heart rate,
trends and the workload ratio. This module only does calculations: it does not
import FastAPI or Pydantic and does not read files or databases, so every
function can be tested by passing in plain Activity objects.
"""

import calendar
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from endurance.domain.training import Activity

Period = Literal["week", "month"]

# Workload windows in days, see acute_chronic_ratio.
ACUTE_DAYS = 7
CHRONIC_DAYS = 28


# Periods ---------------------------------------------------------------------


def period_start(day: date, period: Period) -> date:
    """Return the first day of the week or month that contains `day`.

    Weeks start on Monday.
        period_start(date(2026, 11, 1), "week")  -> date(2026, 10, 26)
        period_start(date(2026, 11, 1), "month") -> date(2026, 11, 1)
    """
    if period == "week":
        return day - timedelta(days=day.weekday())
    return day.replace(day=1)


def period_end(start: date, period: Period) -> date:
    """Return the last day of the period that begins on `start` (inclusive).

    period_end(date(2026, 10, 26), "week") -> date(2026, 11, 1)
    period_end(date(2028, 2, 1), "month")  -> date(2028, 2, 29), a leap year
    """
    if period == "week":
        return start + timedelta(days=6)
    last_day = calendar.monthrange(start.year, start.month)[1]
    return start.replace(day=last_day)


def previous_period_start(start: date, period: Period) -> date:
    """Return the start of the period just before the one beginning on `start`.

    For months we step back one day into the previous month and take its first
    day, which also handles January:
        previous_period_start(date(2027, 1, 1), "month") -> date(2026, 12, 1)
    """
    if period == "week":
        return start - timedelta(days=7)
    return period_start(start - timedelta(days=1), "month")


def local_date(activity: Activity, reporting_timezone: ZoneInfo) -> date:
    """Return the calendar date of the activity's start in the athlete's timezone.

    Start times are stored in UTC. A run at 23:30 UTC on 31 October started at
    00:30 on 1 November in Berlin, so in Berlin it belongs to November.
    """
    return activity.started_at.astimezone(reporting_timezone).date()


# Totals and derived metrics --------------------------------------------------


@dataclass(frozen=True)
class SportTotals:
    """Totals for one sport in one period.

    A value that no session recorded is None, not 0. Strength sessions, for
    example, usually have no distance, and "no distance" is different from
    "0 km".
    """

    sessions: int
    moving_seconds: int
    distance_meters: float | None
    elevation_gain_meters: float | None
    average_speed_meters_per_second: float | None
    pace_seconds_per_km: float | None
    average_heart_rate_bpm: float | None


def summarize_sport(activities: Sequence[Activity]) -> SportTotals:
    """Add up a group of sessions, usually one sport in one week or month.

    Speed and pace only use the sessions that recorded a distance. Example: a
    10 km run in 50 minutes plus a 60-minute treadmill session without distance
    gives a pace of 5:00 /km. Counting the treadmill time would wrongly give
    11:00 /km.

    Heart rate is weighted by moving time. Example: 60 minutes at 150 bpm and
    30 minutes at 120 bpm average to 140 bpm, not (150 + 120) / 2 = 135.
    """
    # (distance, seconds) for each session that recorded a distance.
    measured = [
        (a.distance_meters, a.moving_seconds) for a in activities if a.distance_meters is not None
    ]
    distance = sum(meters for meters, _ in measured) if measured else None
    measured_seconds = sum(seconds for _, seconds in measured)

    speed = None
    if distance is not None and measured_seconds > 0:
        speed = distance / measured_seconds
    # A distance of 0 has no pace: it would be "infinite minutes per km".
    pace = measured_seconds / (distance / 1000) if distance else None

    elevations = [a.elevation_gain for a in activities if a.elevation_gain is not None]

    # (heart rate, seconds) for each session that recorded a heart rate.
    heart_rates = [
        (a.average_heart_rate_bpm, a.moving_seconds)
        for a in activities
        if a.average_heart_rate_bpm is not None
    ]
    heart_rate_seconds = sum(seconds for _, seconds in heart_rates)
    heart_rate = None
    if heart_rate_seconds > 0:
        heart_rate = sum(bpm * seconds for bpm, seconds in heart_rates) / heart_rate_seconds

    return SportTotals(
        sessions=len(activities),
        moving_seconds=sum(a.moving_seconds for a in activities),
        distance_meters=distance,
        elevation_gain_meters=sum(elevations) if elevations else None,
        average_speed_meters_per_second=speed,
        pace_seconds_per_km=pace,
        average_heart_rate_bpm=heart_rate,
    )


@dataclass(frozen=True)
class PeriodReport:
    """One week or month: totals per sport and the sessions behind them."""

    period: Period
    start: date
    end: date
    totals_by_sport: dict[str, SportTotals]
    activities: tuple[Activity, ...]

    @property
    def moving_seconds(self) -> int:
        """Total moving time of all sports, computed so it cannot disagree with the totals."""
        return sum(totals.moving_seconds for totals in self.totals_by_sport.values())


def _newest_first(activity: Activity) -> tuple[float, int]:
    """Sort key: latest start first; equal starts by ascending source_id."""
    return (-activity.started_at.timestamp(), activity.source_id)


def summarize_periods(
    activities: Iterable[Activity], reporting_timezone: ZoneInfo, period: Period
) -> list[PeriodReport]:
    """Group activities into weeks or months, newest period first.

    The result has one entry for every period between the oldest and the newest
    activity, including periods without training. Example, weekly, with runs on
    6 and 20 October 2026:
        [week of 19 Oct: 1 run, week of 12 Oct: empty, week of 5 Oct: 1 run]
    Keeping the empty week lets charts and trends show the break in training.
    """
    by_start: defaultdict[date, list[Activity]] = defaultdict(list)
    for activity in activities:
        start = period_start(local_date(activity, reporting_timezone), period)
        by_start[start].append(activity)
    if not by_start:
        return []

    reports: list[PeriodReport] = []
    # Walk from the newest period back to the oldest, one period at a time.
    start, oldest = max(by_start), min(by_start)
    while start >= oldest:
        sessions = sorted(by_start.get(start, []), key=_newest_first)
        by_sport: defaultdict[str, list[Activity]] = defaultdict(list)
        for activity in sessions:
            by_sport[activity.sport].append(activity)
        reports.append(
            PeriodReport(
                period=period,
                start=start,
                end=period_end(start, period),
                totals_by_sport={
                    sport: summarize_sport(group) for sport, group in by_sport.items()
                },
                activities=tuple(sessions),
            )
        )
        start = previous_period_start(start, period)
    return reports


# Trends ----------------------------------------------------------------------


@dataclass(frozen=True)
class Trend:
    """How one period compares with the periods before it.

    change_from_previous is a fraction: 0.25 means 25 % more training than the
    period before, -0.5 means half as much. It is None for the oldest period
    and after a period with no training, where a percentage has no meaning.
    """

    start: date
    moving_seconds: int
    change_from_previous: float | None
    rolling_average_seconds: float


def training_trend(reports: Sequence[PeriodReport], window: int = 4) -> list[Trend]:
    """Compare each period with the previous one and with a rolling average.

    `reports` must be newest first without gaps, as summarize_periods returns
    them. Example with the demo weeks, in minutes: 215, 130, 180, 140.
        newest week: change (215 - 130) / 130 = +65 %,
                     rolling average (215 + 130 + 180 + 140) / 4 = 166 min
        oldest week: change None, rolling average 140 min (only itself)
    The oldest periods average over fewer than `window` periods because there
    is no older data.
    """
    if window < 1:
        raise ValueError(f"window must be at least 1, got {window}")
    seconds = [report.moving_seconds for report in reports]
    trends: list[Trend] = []
    for index, report in enumerate(reports):
        # The list is newest first, so the previous period is the next item.
        previous = seconds[index + 1] if index + 1 < len(seconds) else None
        change = (seconds[index] - previous) / previous if previous else None
        recent = seconds[index : index + window]
        trends.append(
            Trend(
                start=report.start,
                moving_seconds=seconds[index],
                change_from_previous=change,
                rolling_average_seconds=sum(recent) / len(recent),
            )
        )
    return trends


# Workload --------------------------------------------------------------------


def acute_chronic_ratio(
    activities: Iterable[Activity], as_of: date, reporting_timezone: ZoneInfo
) -> float | None:
    """Compare the last 7 days of training with the average week of the last 28.

    acute   = moving time on the 7 days ending on `as_of`
    chronic = moving time on the 28 days ending on `as_of`, divided by 4
    ratio   = acute / chronic

    Example: 6 h in the last 7 days and 20 h in the last 28 days gives
    6 / (20 / 4) = 1.2, a week a little above the usual load. Coaches often
    read 0.8 to 1.3 as a steady build and values well above 1.5 as a jump that
    raises injury risk. Activities after `as_of` are ignored. Returns None when
    the 28 days contain no training.
    """
    acute_from = as_of - timedelta(days=ACUTE_DAYS - 1)
    chronic_from = as_of - timedelta(days=CHRONIC_DAYS - 1)
    acute = chronic = 0
    for activity in activities:
        day = local_date(activity, reporting_timezone)
        if chronic_from <= day <= as_of:
            chronic += activity.moving_seconds
            # The 7-day window lies inside the 28-day window.
            if day >= acute_from:
                acute += activity.moving_seconds
    if chronic == 0:
        return None
    average_week = chronic / (CHRONIC_DAYS / ACUTE_DAYS)
    return acute / average_week


@dataclass(frozen=True)
class DailyLoad:
    """Training load on one day, looking back from that day."""

    day: date
    acute_seconds: int  # moving time in the 7 days ending on `day`
    chronic_weekly_seconds: float  # moving time in the 28 days ending on `day`, divided by 4
    ratio: float | None  # acute / chronic, None without training in the 28 days


def workload_history(
    activities: Iterable[Activity], first_day: date, last_day: date, reporting_timezone: ZoneInfo
) -> list[DailyLoad]:
    """Return the workload numbers for every day from first_day to last_day, oldest first.

    It is acute_chronic_ratio evaluated on each day, so a chart can show how
    the last week compares with the usual week over time. Example: after a
    recovery week, acute load drops below chronic load and the ratio falls
    below 1; the next build week pushes it back above 1.
    """
    seconds_by_day: defaultdict[date, int] = defaultdict(int)
    for activity in activities:
        seconds_by_day[local_date(activity, reporting_timezone)] += activity.moving_seconds

    history: list[DailyLoad] = []
    day = first_day
    while day <= last_day:
        acute = sum(seconds_by_day[day - timedelta(days=n)] for n in range(ACUTE_DAYS))
        chronic = sum(seconds_by_day[day - timedelta(days=n)] for n in range(CHRONIC_DAYS))
        average_week = chronic / (CHRONIC_DAYS / ACUTE_DAYS)
        history.append(
            DailyLoad(
                day=day,
                acute_seconds=acute,
                chronic_weekly_seconds=average_week,
                ratio=acute / average_week if chronic else None,
            )
        )
        day += timedelta(days=1)
    return history
