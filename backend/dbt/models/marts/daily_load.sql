-- Acute and chronic load for every calendar day, rest days included, with
-- the same definition as acute_chronic_ratio in endurance/domain/reports.py:
--   acute   = moving time in the 7 days ending on that day
--   chronic = moving time in the 28 days ending on that day, divided by 4
--   ratio   = acute / chronic, null without training in the 28 days
-- Example: 6 h in the last 7 days and 20 h in the last 28 -> 6 / (20 / 4) = 1.2
--
-- Window functions count rows, not days, so every day needs a row: the date
-- spine below adds rest days with 0 seconds, from each athlete's first
-- training day to their last.

with per_day as (
    select athlete_id, source, local_date, sum(moving_seconds) as moving_seconds
    from {{ ref('fct_activities') }}
    group by athlete_id, source, local_date
),

spans as (
    select athlete_id, source, min(local_date) as first_day, max(local_date) as last_day
    from per_day
    group by athlete_id, source
),

spine as (
    select spans.athlete_id, spans.source, day::date as local_date
    from spans
    cross join lateral generate_series(spans.first_day, spans.last_day, interval '1 day') as day
),

days as (
    select
        spine.athlete_id,
        spine.source,
        spine.local_date,
        coalesce(per_day.moving_seconds, 0) as moving_seconds
    from spine
    left join per_day using (athlete_id, source, local_date)
),

windows as (
    select
        *,
        sum(moving_seconds) over (
            partition by athlete_id, source order by local_date
            rows between 6 preceding and current row
        ) as acute_seconds,
        sum(moving_seconds) over (
            partition by athlete_id, source order by local_date
            rows between 27 preceding and current row
        ) as chronic_seconds
    from days
)

select
    athlete_id,
    source,
    local_date,
    moving_seconds,
    acute_seconds,
    chronic_seconds / 4.0 as chronic_weekly_seconds,
    acute_seconds / nullif(chronic_seconds / 4.0, 0) as acute_chronic_ratio
from windows
