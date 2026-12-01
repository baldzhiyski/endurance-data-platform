-- The activity fact table: one row per session, with the calendar dates it
-- belongs to in the athlete's own timezone. Example:
--   a run at 23:30 UTC on 31 October, athlete in Europe/Berlin
--   -> local_date 2026-11-01, week_start 2026-10-26, month_start 2026-11-01
-- Weeks start on Monday (date_trunc('week') in PostgreSQL), like the API.

with activities as (
    select * from {{ ref('stg_activities') }}
),

athletes as (
    select * from {{ ref('dim_athletes') }}
),

localized as (
    select
        activities.*,
        (activities.started_at at time zone athletes.timezone)::date as local_date
    from activities
    join athletes using (athlete_id)
)

select
    activity_id,
    athlete_id,
    source,
    source_id,
    sport,
    started_at,
    local_date,
    date_trunc('week', local_date)::date as week_start,
    date_trunc('month', local_date)::date as month_start,
    moving_seconds,
    distance_meters,
    average_speed_mps,
    -- Pace only exists with a distance: 10 km in 3000 s -> 300 s/km (5:00 /km).
    case
        when distance_meters > 0 then moving_seconds / (distance_meters / 1000)
    end as pace_seconds_per_km,
    average_heart_rate_bpm,
    maximum_heart_rate_bpm,
    elevation_gain_meters,
    elevation_loss_meters
from localized
