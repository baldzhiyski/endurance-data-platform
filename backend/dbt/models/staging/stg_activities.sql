-- One row per activity, with the column names the marts use. Nothing else
-- happens here: no joins, no filters, no business rules. Example row:
--   activity_id=88, athlete_id=1, source='demo', source_id=1153, sport='trail_run',
--   started_at=2026-11-28 06:31+00, moving_seconds=14700, distance_meters=34512.4, ...

select
    id as activity_id,
    athlete_id,
    source,
    source_id,
    sport,
    started_at,
    moving_seconds,
    distance_meters,
    average_speed_meters_per_second as average_speed_mps,
    average_heart_rate_bpm,
    maximum_heart_rate_bpm,
    minimum_heart_rate_bpm,
    elevation_gain as elevation_gain_meters,
    elevation_loss as elevation_loss_meters
from {{ source('app', 'activities') }}
