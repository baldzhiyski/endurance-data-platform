"""Training reports and single activities, from the demo season or from Strava.

GET /api/report?source=demo&period=week      weeks, totals, trends, workload
GET /api/activities/1042?source=demo         one activity
"""

from dataclasses import asdict
from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from endurance.api.dependencies import (
    DEMO_ATHLETE_ID,
    ReportActivities,
    ReportingTimezone,
    Repository,
    Source,
)
from endurance.api.schemas import (
    ActivityOut,
    LoadPointOut,
    PeriodOut,
    ReportOut,
    SportTotalsOut,
    WorkloadOut,
)
from endurance.domain import reports

report_router = APIRouter(prefix="/api", tags=["reports"])


@report_router.get("/report")
def report(
    activities: ReportActivities,
    zone: ReportingTimezone,
    source: Source = "demo",
    period: reports.Period = "week",
    start: Annotated[date | None, Query(description="First local day, inclusive")] = None,
    end: Annotated[date | None, Query(description="Last local day, inclusive")] = None,
) -> ReportOut:
    """Weeks or months with totals, derived metrics, trends and the workload ratio."""
    if start is not None and end is not None and end < start:
        raise HTTPException(status_code=422, detail="end must be on or after start.")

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
    load: list[LoadPointOut] = []
    if activities:
        as_of = end or max(reports.local_date(activity, zone) for activity in activities)
        workload = WorkloadOut(
            as_of=as_of, acute_chronic_ratio=reports.acute_chronic_ratio(activities, as_of, zone)
        )
        if periods:
            history = reports.workload_history(activities, periods[-1].start, as_of, zone)
            load = [LoadPointOut(**asdict(point)) for point in history]

    return ReportOut(
        source=source,
        timezone=zone.key,
        period=period,
        workload=workload,
        load=load,
        periods=[_period_out(report, trend) for report, trend in zip(periods, trends, strict=True)],
    )


@report_router.get("/activities/{source_id}")
async def activity(source_id: int, repository: Repository, source: Source = "demo") -> ActivityOut:
    """One session, for the dashboard's detail drawer. Only waiting, no heavy work: async."""
    found = await repository.get_activity(DEMO_ATHLETE_ID, source, source_id)
    if found is None:
        raise HTTPException(status_code=404, detail=f"Activity {source_id} not found.")
    return ActivityOut.model_validate(found)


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
