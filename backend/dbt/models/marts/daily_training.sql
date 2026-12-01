-- Training per athlete, source, day and sport. Days without training have no
-- row here; daily_load fills them in. Example:
--   athlete 1, demo, 2026-11-28, trail_run: 1 session, 14700 s, 34512.4 m, 1682 m climb

select
    athlete_id,
    source,
    local_date,
    sport,
    count(*) as sessions,
    sum(moving_seconds) as moving_seconds,
    sum(distance_meters) as distance_meters,
    sum(elevation_gain_meters) as elevation_gain_meters
from {{ ref('fct_activities') }}
group by athlete_id, source, local_date, sport
