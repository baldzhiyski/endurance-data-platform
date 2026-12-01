"""A generated year of training for the demo dashboard and the portfolio showcase.

The ten hand-written activities in demo.py are kept small on purpose so tests
can check every number by hand. They are too few to fill a dashboard. This
module builds a plausible year for a trail runner who also rides, swims, lifts
and skis, so every chart has something real to show:

  - the seasons change the training: indoor rides and ski tours in winter,
    long trail runs, hikes and open-water swims in summer
  - five races, each with an easier week before it and a recovery week after
  - a flu in January (a week with nothing, then a slow return) and a training
    camp in August (the biggest week of the year)
  - fitness improves: the same easy run is about 6 % faster in November than
    in December, at a slightly lower heart rate; summer heat adds a few beats
  - sessions start at different times of day: early runs, lunch runs, evening
    strength and yoga

A fixed random seed makes the year identical on every run, so screenshots,
tests and the API stay stable. Example of one normal build week in spring:
    Mon  strength 45 min           Fri  easy lunch run 40 min
    Tue  intervals 60 min          Sat  long trail run 2-3 h
    Wed  ride 75 min or swim       Sun  long ride, or an easy run
    Thu  tempo run 50 min
"""

import random
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

from endurance.domain.training import Activity, ActivitySummary, normalize_activity

SEASON_END = date(2026, 11, 29)  # a Sunday: the day after the last race
SEASON_WEEKS = 52
LOCAL_ZONE = ZoneInfo("Europe/Berlin")


@dataclass(frozen=True)
class SessionType:
    """How one kind of session usually looks at the start of the year.

    pace_seconds_per_km is the typical pace. Rides, swims and ski tours use it
    too: a ride at 30 km/h is 120 s per km, a swim at 2:05 per 100 m is 1250 s
    per km. `improves` says whether fitness makes it faster over the year.
    """

    sport_type: str
    pace_seconds_per_km: float | None  # None: no distance (strength, yoga)
    climb_meters_per_km: float
    heart_rate_bpm: float
    improves: bool = True


RUN_EASY = SessionType("Run", 340, 6, 143)
RUN_TEMPO = SessionType("Run", 292, 5, 161)
RUN_INTERVALS = SessionType("Run", 300, 4, 158)
RUN_LONG = SessionType("Run", 348, 9, 146)
TRAIL_RUN = SessionType("TrailRun", 455, 45, 151)
TRAIL_LONG = SessionType("TrailRun", 478, 55, 147)
RIDE = SessionType("Ride", 124, 9, 132)
RIDE_INDOOR = SessionType("Ride", 116, 0, 138)
SWIM = SessionType("Swim", 1250, 0, 134)
STRENGTH = SessionType("WeightTraining", None, 0, 114, improves=False)
YOGA = SessionType("Yoga", None, 0, 90, improves=False)
HIKE = SessionType("Hike", 720, 88, 117, improves=False)
WALK = SessionType("Walk", 690, 7, 97, improves=False)
# Not one of the sports the dashboard knows by name: it shows the open sport
# model at work (a generated label and a neutral colour).
SKI_TOUR = SessionType("BackcountrySki", 610, 150, 137, improves=False)

# (weekday, session type, base minutes, local start time). Monday is 0.
PlannedSession = tuple[int, SessionType, float, time]


@dataclass(frozen=True)
class Race:
    day: date
    start: time
    sport_type: str
    distance_km: float
    climb_meters: float
    pace_seconds_per_km: float
    heart_rate_bpm: float


RACES = [
    Race(date(2026, 3, 22), time(9, 30), "Run", 21.1, 62, 281, 171),  # road half marathon
    Race(date(2026, 5, 9), time(8, 0), "TrailRun", 30.4, 1250, 446, 162),  # trail 30K
    Race(date(2026, 6, 27), time(7, 0), "TrailRun", 43.1, 2180, 505, 156),  # mountain marathon
    Race(date(2026, 9, 5), time(6, 0), "TrailRun", 64.2, 2950, 561, 149),  # ultra
    Race(date(2026, 11, 28), time(7, 30), "Trail Run", 34.5, 1682, 430, 164),  # autumn trail race
]

ILLNESS_WEEK = date(2026, 1, 12)  # a flu: nothing this week, a gentle week after
CAMP_WEEK = date(2026, 8, 10)  # a week in the mountains: the biggest week of the year
HOLIDAY_WEEK = date(2025, 12, 22)  # Christmas: fewer runs, more time on skis


def generate_season(
    end: date = SEASON_END, weeks: int = SEASON_WEEKS, seed: int = 7
) -> list[ActivitySummary]:
    """Return the year as provider-style summaries, oldest first.

    Weekly volume grows from about 80 % to 115 % of the base plan over the
    year, with every fourth week easier. Race weeks, the weeks around them,
    the flu and the camp override that rhythm.
    """
    rng = random.Random(seed)
    first_monday = end - timedelta(days=end.weekday()) - timedelta(weeks=weeks - 1)
    races = {race.day - timedelta(days=race.day.weekday()): race for race in RACES}
    summaries: list[ActivitySummary] = []

    for week in range(weeks):
        monday = first_monday + timedelta(weeks=week)
        progress = week / max(1, weeks - 1)  # 0 in the first week, 1 in the last
        load, plan = _week(rng, monday, week, races)
        for weekday, session, minutes, start in plan:
            # Life happens: about one planned session in fourteen is skipped.
            if load < 1.4 and rng.random() < 0.07:
                continue
            scaled = minutes * load * rng.uniform(0.88, 1.12)
            day = monday + timedelta(days=weekday)
            summaries.append(
                _summary(len(summaries) + 1000, session, day, start, scaled, progress, rng)
            )
        race = races.get(monday)
        if race is not None:
            summaries.append(_race(len(summaries) + 1000, race, rng))
    return summaries


def _week(
    rng: random.Random, monday: date, week: int, races: dict[date, Race]
) -> tuple[float, list[PlannedSession]]:
    """The load factor and the sessions planned for the week starting on `monday`.

    Example: the week before a race keeps the usual plan at 80 % of its time;
    the race week itself has only two short runs, and the race is added on top.
    """
    base = 0.8 + 0.35 * week / 51
    next_week, last_week = monday + timedelta(weeks=1), monday - timedelta(weeks=1)
    if monday == ILLNESS_WEEK:
        return 0, []
    if monday == ILLNESS_WEEK + timedelta(weeks=1):
        return 0.55, [
            (2, RUN_EASY, 35, time(12, 15)),
            (4, YOGA, 35, time(19, 0)),
            (6, WALK, 60, time(14, 0)),
        ]
    if monday in races:
        return 0.9, [(1, RUN_EASY, 40, time(6, 45)), (3, RUN_INTERVALS, 35, time(6, 45))]
    if last_week in races:
        return 0.85, [
            (1, YOGA, 40, time(19, 0)),
            (2, RUN_EASY, 35, time(12, 15)),
            (4, RIDE, 60, time(17, 30)),
            (6, HIKE, 120, time(10, 0)),
        ]
    if monday == CAMP_WEEK:
        return 1.5, [
            (0, TRAIL_RUN, 70, time(8, 0)),
            (1, HIKE, 150, time(9, 0)),
            (2, TRAIL_LONG, 120, time(7, 30)),
            (3, SWIM, 40, time(17, 0)),
            (4, TRAIL_RUN, 80, time(8, 0)),
            (5, TRAIL_LONG, 170, time(7, 0)),
            (6, HIKE, 200, time(8, 30)),
        ]

    plan = _season_plan(rng, monday, week)
    if next_week in races:
        load = 0.8 * base
    elif monday == HOLIDAY_WEEK:
        load = 0.9 * base
    elif week % 4 == 3:
        load = 0.65 * base  # every fourth week is easier
    else:
        load = base
    return load, plan


def _season_plan(rng: random.Random, monday: date, week: int) -> list[PlannedSession]:
    """A normal week, shaped by the time of year."""
    month = monday.month
    if month in (12, 1, 2):
        plan: list[PlannedSession] = [
            (0, STRENGTH, 45, time(18, 0)),
            (1, RUN_INTERVALS, 55, time(6, 30)),
            (2, RIDE_INDOOR, 60, time(18, 30)),
            (3, RUN_EASY, 45, time(12, 15)),
            (4, YOGA, 35, time(19, 0)),
            (5, RUN_LONG, 95, time(9, 0)),
            (6, RIDE_INDOOR, 80, time(10, 0)),
        ]
        # Snow on the weekend: a ski tour instead of the long run or the ride.
        if monday == HOLIDAY_WEEK or rng.random() < 0.45:
            plan[6] = (6, SKI_TOUR, 200, time(8, 30))
        if monday == HOLIDAY_WEEK:
            plan[5] = (5, SKI_TOUR, 230, time(8, 0))
        return plan

    if month in (6, 7, 8):
        plan = [
            (0, YOGA if week % 2 else STRENGTH, 40, time(18, 30)),
            (1, RUN_INTERVALS, 60, time(6, 15)),
            (2, SWIM, 50, time(7, 0)),
            (3, TRAIL_RUN, 70, time(18, 0)),
            (4, RUN_EASY, 40, time(12, 15)),
            (5, TRAIL_LONG, 170, time(7, 0)),
            (6, HIKE, 190, time(9, 0)),
        ]
        if rng.random() < 0.4:
            plan[6] = (6, RIDE, 160, time(8, 0))
        return plan

    # Spring (March to May) and autumn (September to November).
    plan = [
        (0, STRENGTH, 45, time(18, 0)),
        (1, RUN_INTERVALS, 60, time(6, 30)),
        (
            2,
            SWIM if week % 2 else RIDE,
            50 if week % 2 else 75,
            time(7, 0) if week % 2 else time(17, 30),
        ),
        (3, RUN_TEMPO, 50, time(6, 45)),
        (4, RUN_EASY if rng.random() < 0.5 else YOGA, 40, time(12, 15)),
        (5, TRAIL_LONG if month >= 9 or month == 5 else RUN_LONG, 140, time(8, 0)),
        (6, RIDE, 130, time(9, 0)),
    ]
    roll = rng.random()
    if roll < 0.2:
        plan[6] = (6, HIKE, 170, time(9, 30))
    elif roll < 0.4:
        plan[6] = (6, RUN_EASY, 55, time(9, 0))
    if rng.random() < 0.25:
        plan.append((6, WALK, 50, time(17, 30)))  # an evening walk after the long day
    return plan


def _summary(
    source_id: int,
    session: SessionType,
    day: date,
    local_start: time,
    minutes: float,
    progress: float,
    rng: random.Random,
) -> ActivitySummary:
    """Build one summary. Distance, speed and climb all follow from the duration.

    Example: a 60-minute easy run in December at about 340 s/km covers about
    10.6 km; the same run in November is about 6 % faster (about 320 s/km)
    and the heart rate is about 3 beats lower.
    """
    moving_time = round(minutes * 60)
    start = datetime.combine(day, local_start, LOCAL_ZONE) + timedelta(minutes=rng.randint(-20, 20))
    heat = 3.0 if day.month in (6, 7, 8) else 0.0  # summer heat raises the heart rate
    fitness = 3.0 * progress if session.improves else 0.0
    heart_rate = session.heart_rate_bpm + heat - fitness + rng.uniform(-4, 4)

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
        speed_up = 1.03 - 0.06 * progress if session.improves else 1.0
        pace = session.pace_seconds_per_km * speed_up * rng.uniform(0.96, 1.04)
        distance = moving_time / pace * 1000
        climb = distance / 1000 * session.climb_meters_per_km * rng.uniform(0.7, 1.3)
        summary["distance"] = round(distance, 1)
        summary["average_speed"] = round(distance / moving_time, 3)
        summary["elevation_gain"] = round(climb, 1)
        summary["elevation_loss"] = round(climb * rng.uniform(0.95, 1.05), 1)
    return summary


def _race(source_id: int, race: Race, rng: random.Random) -> ActivitySummary:
    """A race: the distance and climb are fixed, the time follows from the pace.

    Example: the autumn trail race, 34.5 km at about 430 s/km, takes about 4 h 07.
    """
    distance = race.distance_km * 1000
    moving_time = round(race.distance_km * race.pace_seconds_per_km * rng.uniform(0.99, 1.01))
    start = datetime.combine(race.day, race.start, LOCAL_ZONE)
    heart_rate = race.heart_rate_bpm + rng.uniform(-2, 2)
    return {
        "id": source_id,
        "sport_type": race.sport_type,
        "start_date": start.astimezone(UTC).isoformat(),
        "moving_time": moving_time,
        "distance": round(distance, 1),
        "average_speed": round(distance / moving_time, 3),
        "average_heart_rate": round(heart_rate, 1),
        "maximum_heart_rate": round(heart_rate + rng.uniform(14, 20), 1),
        "minimum_heart_rate": round(rng.uniform(70, 95), 1),
        "elevation_gain": race.climb_meters,
        "elevation_loss": round(race.climb_meters * rng.uniform(0.98, 1.02), 1),
    }


@lru_cache
def load_season_activities() -> tuple[Activity, ...]:
    """The generated year, normalized like any other source. Built once per process."""
    return tuple(normalize_activity(summary) for summary in generate_season())
