"""Response schemas: the JSON contract the dashboard depends on.

These are DTOs. They may look like the domain types, but they belong to the
HTTP layer, so the domain can change without breaking the frontend.
"""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ActivityOut(BaseModel):
    """One session in a week's drill-down."""

    # Read fields from the Activity dataclass's attributes, not only from dicts.
    model_config = ConfigDict(from_attributes=True)

    source_id: int
    sport: str
    started_at: datetime
    moving_seconds: int
    # validation_alias: the domain attribute name to read from.
    # The field name: the key written to JSON.
    average_speed: float | None = Field(validation_alias="average_speed_meters_per_second")
    average_heart_rate: float | None = Field(validation_alias="average_heart_rate_bpm")
    maximum_heart_rate: float | None = Field(validation_alias="maximum_heart_rate_bpm")
    minimum_heart_rate: float | None = Field(validation_alias="minimum_heart_rate_bpm")
    distance_meters: float | None
    elevation_gain: float | None
    elevation_loss: float | None


class WeekOut(BaseModel):
    """Training totals for one Monday-to-Sunday week, newest sessions first."""

    week_start: date
    seconds_by_sport: dict[str, int]
    activities: list[ActivityOut]


class DemoReport(BaseModel):
    """Response of GET /api/demo/weeks."""

    source: Literal["synthetic"]
    timezone: str
    weeks: list[WeekOut]


class SportTotalsOut(BaseModel):
    """One sport's totals inside a period, largest training time first."""

    sport: str
    sessions: int
    moving_seconds: int
    distance_meters: float | None
    elevation_gain_meters: float | None
    average_speed_meters_per_second: float | None
    pace_seconds_per_km: float | None
    average_heart_rate_bpm: float | None


class PeriodOut(BaseModel):
    """One week or month with its trend values."""

    start: date
    end: date
    moving_seconds: int
    change_from_previous: float | None = Field(description="0.25 means +25 % on the period before")
    rolling_average_seconds: float
    sports: list[SportTotalsOut]
    activities: list[ActivityOut]


class WorkloadOut(BaseModel):
    """Acute:chronic workload ratio: last 7 days against the 28-day weekly average."""

    as_of: date
    acute_chronic_ratio: float | None


class ReportOut(BaseModel):
    """Response of GET /api/demo/report."""

    source: Literal["synthetic"]
    timezone: str
    period: Literal["week", "month"]
    workload: WorkloadOut | None
    periods: list[PeriodOut]
