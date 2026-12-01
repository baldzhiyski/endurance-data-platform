-- Weekly totals per sport, with the same rules as summarize_sport in
-- endurance/domain/reports.py, so the API and the marts agree:
--   distance, speed and pace only count sessions that recorded a distance:
--     10 km in 50 min + 60 min treadmill without distance -> pace 5:00 /km, not 11:00
--   heart rate is weighted by moving time:
--     60 min at 150 bpm + 30 min at 120 bpm -> 140 bpm, not 135
--   a total nobody recorded stays null instead of 0 (sum() of only nulls is null)

with measured as (
    select
        *,
        case when distance_meters is not null then moving_seconds end as distance_seconds,
        case when average_heart_rate_bpm is not null then moving_seconds end as heart_rate_seconds
    from {{ ref('fct_activities') }}
),

weekly as (
    select
        athlete_id,
        source,
        week_start,
        sport,
        count(*) as sessions,
        sum(moving_seconds) as moving_seconds,
        sum(distance_meters) as distance_meters,
        sum(distance_seconds) as distance_seconds,
        sum(elevation_gain_meters) as elevation_gain_meters,
        sum(average_heart_rate_bpm * heart_rate_seconds) as heart_beats,
        sum(heart_rate_seconds) as heart_rate_seconds
    from measured
    group by athlete_id, source, week_start, sport
)

select
    athlete_id,
    source,
    week_start,
    sport,
    sessions,
    moving_seconds,
    distance_meters,
    elevation_gain_meters,
    distance_meters / nullif(distance_seconds, 0) as average_speed_mps,
    distance_seconds / nullif(distance_meters / 1000, 0) as pace_seconds_per_km,
    heart_beats / nullif(heart_rate_seconds, 0) as average_heart_rate_bpm
from weekly
