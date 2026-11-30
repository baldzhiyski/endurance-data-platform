"""Routes over the synthetic demo source."""

from dataclasses import asdict
from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from endurance.api.dependencies import ReportingTimezone
from endurance.api.schemas import (
    ActivityOut,
    DemoReport,
    PeriodOut,
    ReportOut,
    SportTotalsOut,
    WeekOut,
    WorkloadOut,
)
from endurance.domain import reports
from endurance.domain.training import summarize_weeks
from endurance.sources.demo import load_demo_activities

demo_router = APIRouter(prefix="/api/demo", tags=["demo"])


@demo_router.get("/weeks")
def demo_weeks(zone: ReportingTimezone) -> DemoReport:
    """Weekly time per sport. Superseded by /report; kept until the old UI is gone."""
    weeks = summarize_weeks(load_demo_activities(), zone)
    return DemoReport(
        source="synthetic",
        timezone=zone.key,
        weeks=[WeekOut.model_validate(week) for week in weeks],
    )


@demo_router.get("/report")
def demo_report(
    zone: ReportingTimezone,
    period: reports.Period = "week",
    start: Annotated[date | None, Query(description="First local day, inclusive")] = None,
    end: Annotated[date | None, Query(description="Last local day, inclusive")] = None,
) -> ReportOut:
    """Weeks or months with totals, derived metrics, trends and the workload ratio."""
    if start is not None and end is not None and end < start:
        raise HTTPException(status_code=422, detail="end must be on or after start.")

    activities = load_demo_activities()
    in_range = [
        activity
        for activity in activities
        if (start is None or reports.local_date(activity, zone) >= start)
        and (end is None or reports.local_date(activity, zone) <= end)
    ]
    periods = reports.summarize_periods(in_range, zone, period)
    trends = reports.training_trend(periods)

    # Workload looks at ALL history up to as_of: the chronic window reaches
    # 28 days back, usually before `start`.
    workload = None
    if activities:
        as_of = end or max(reports.local_date(activity, zone) for activity in activities)
        workload = WorkloadOut(
            as_of=as_of, acute_chronic_ratio=reports.acute_chronic_ratio(activities, as_of, zone)
        )

    return ReportOut(
        source="synthetic",
        timezone=zone.key,
        period=period,
        workload=workload,
        periods=[_period_out(report, trend) for report, trend in zip(periods, trends, strict=True)],
    )


@demo_router.get("/activities/{source_id}")
def demo_activity(source_id: int) -> ActivityOut:
    """One session, for the dashboard's detail drawer."""
    for activity in load_demo_activities():
        if activity.source_id == source_id:
            return ActivityOut.model_validate(activity)
    raise HTTPException(status_code=404, detail=f"Activity {source_id} not found.")


def _period_out(report: reports.PeriodReport, trend: reports.Trend) -> PeriodOut:
    by_time = sorted(
        report.totals_by_sport.items(), key=lambda item: (-item[1].moving_seconds, item[0])
    )
    return PeriodOut(
        start=report.start,
        end=report.end,
        moving_seconds=trend.moving_seconds,
        change_from_previous=trend.change_from_previous,
        rolling_average_seconds=trend.rolling_average_seconds,
        sports=[SportTotalsOut(sport=sport, **asdict(totals)) for sport, totals in by_time],
        activities=[ActivityOut.model_validate(activity) for activity in report.activities],
    )
