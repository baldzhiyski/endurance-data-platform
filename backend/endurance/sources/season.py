"""A generated 26-week training season for the demo dashboard.

The ten hand-written activities in demo.py are kept small on purpose so tests
can check every number by hand. They are too few to fill a dashboard. This
module builds a plausible season instead: a weekly routine of runs, trail runs,
rides, swims and strength sessions, three build weeks followed by one easier
week, a slow rise in volume, and a trail race on the last Saturday.

A fixed random seed makes the season identical on every run, so screenshots
and the API stay stable. Example of one normal build week:
    Mon  strength 45 min         Fri  rest or strength
    Tue  run, intervals 60 min   Sat  long trail run 2-3 h
    Wed  ride or swim            Sun  long ride or easy run
    Thu  easy run 50 min
"""

import random
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

from endurance.domain.training import Activity, ActivitySummary, normalize_activity

SEASON_END = date(2026, 11, 29)  # a Sunday: the day after the season's race
SEASON_WEEKS = 26
LOCAL_ZONE = ZoneInfo("Europe/Berlin")


@dataclass(frozen=True)
class SessionType:
    """How one kind of session usually looks.

    pace_seconds_per_km is the typical pace. Rides and swims use it too:
    a ride at 30 km/h is 120 s per km, a swim at 2:05 per 100 m is 1250 s per km.
    """

    sport_type: str
    pace_seconds_per_km: float | None  # None: no distance (strength, yoga)
    climb_meters_per_km: float
    heart_rate_bpm: float


RUN_EASY = SessionType("Run", 335, 6, 142)
RUN_INTERVALS = SessionType("Run", 290, 4, 161)
TRAIL_RUN = SessionType("TrailRun", 455, 48, 151)
TRAIL_RACE = SessionType("Trail Run", 430, 52, 164)
RIDE = SessionType("Ride", 122, 9, 133)
SWIM = SessionType("Swim", 1250, 0, 137)
STRENGTH = SessionType("WeightTraining", None, 0, 116)
YOGA = SessionType("Yoga", None, 0, 92)
HIKE = SessionType("Hike", 720, 85, 118)

# (weekday, session type, base minutes, local start time). Monday is 0.
PlannedSession = tuple[int, SessionType, float, time]

WEEK_PLAN: list[PlannedSession] = [
    (0, STRENGTH, 45, time(18, 0)),
    (1, RUN_INTERVALS, 60, time(6, 30)),
    (2, RIDE, 75, time(17, 30)),
    (3, RUN_EASY, 50, time(6, 45)),
    (4, YOGA, 35, time(19, 0)),
    (5, TRAIL_RUN, 130, time(8, 0)),
    (6, RIDE, 140, time(9, 0)),
]


def generate_season(
    end: date = SEASON_END, weeks: int = SEASON_WEEKS, seed: int = 7
) -> list[ActivitySummary]:
    """Return the season as provider-style summaries, oldest first.

    Volume grows by about 1.5 % per week. Every fourth week is a recovery
    week at 65 %. The last week is the race week: two short runs and a 4 h
    trail race on Saturday.
    """
    rng = random.Random(seed)
    first_monday = end - timedelta(days=end.weekday()) - timedelta(weeks=weeks - 1)
    summaries: list[ActivitySummary] = []

    for week in range(weeks):
        monday = first_monday + timedelta(weeks=week)
        is_race_week = week == weeks - 1
        is_recovery = week % 4 == 3
        load = (0.65 if is_recovery else 1.0) * (1 + 0.015 * week)

        plan = _race_week() if is_race_week else _normal_week(rng, week)
        for weekday, session, minutes, start in plan:
            # Life happens: about one planned session in twelve is skipped.
            if not is_race_week and rng.random() < 0.08:
                continue
            scaled = minutes if is_race_week else minutes * load * rng.uniform(0.88, 1.12)
            day = monday + timedelta(days=weekday)
            summaries.append(_summary(len(summaries) + 1000, session, day, start, scaled, rng))
    return summaries


def _normal_week(rng: random.Random, week: int) -> list[PlannedSession]:
    plan = list(WEEK_PLAN)
    # Every other Wednesday is a pool session instead of a ride.
    if week % 2 == 1:
        plan[2] = (2, SWIM, 50, time(7, 0))
    # Some Sundays are a long hike or an easy run instead of a ride.
    roll = rng.random()
    if roll < 0.15:
        plan[6] = (6, HIKE, 180, time(9, 30))
    elif roll < 0.35:
        plan[6] = (6, RUN_EASY, 55, time(9, 0))
    return plan


def _race_week() -> list[PlannedSession]:
    return [
        (1, RUN_EASY, 40, time(6, 45)),
        (3, RUN_INTERVALS, 30, time(6, 45)),
        (5, TRAIL_RACE, 245, time(7, 30)),
    ]


def _summary(
    source_id: int,
    session: SessionType,
    day: date,
    local_start: time,
    minutes: float,
    rng: random.Random,
) -> ActivitySummary:
    """Build one summary. Distance, speed and climb all follow from the duration.

    Example: a 60-minute easy run at about 335 s/km covers about 10.7 km at
    about 2.98 m/s and climbs about 6 m per km.
    """
    moving_time = round(minutes * 60)
    start = datetime.combine(day, local_start, LOCAL_ZONE) + timedelta(minutes=rng.randint(-20, 20))
    heart_rate = session.heart_rate_bpm + rng.uniform(-5, 5)

    summary: ActivitySummary = {
        "id": source_id,
        "sport_type": session.sport_type,
        "start_date": start.astimezone(UTC).isoformat(),
        "moving_time": moving_time,
        "average_heart_rate": round(heart_rate, 1),
        "maximum_heart_rate": round(heart_rate + rng.uniform(18, 30), 1),
        "minimum_heart_rate": round(rng.uniform(62, 92), 1),
    }
    if session.pace_seconds_per_km is not None:
        pace = session.pace_seconds_per_km * rng.uniform(0.95, 1.05)
        distance = moving_time / pace * 1000
        climb = distance / 1000 * session.climb_meters_per_km * rng.uniform(0.7, 1.3)
        summary["distance"] = round(distance, 1)
        summary["average_speed"] = round(distance / moving_time, 3)
        summary["elevation_gain"] = round(climb, 1)
        summary["elevation_loss"] = round(climb * rng.uniform(0.95, 1.05), 1)
    return summary


@lru_cache
def load_season_activities() -> tuple[Activity, ...]:
    """The generated season, normalized like any other source. Built once per process."""
    return tuple(normalize_activity(summary) for summary in generate_season())
