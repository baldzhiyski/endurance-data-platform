-- The weekly mart must account for every second of every activity. Returns
-- the weeks where it does not, e.g. if a join silently dropped activities.

with from_activities as (
    select athlete_id, source, week_start, sum(moving_seconds) as activity_seconds
    from {{ ref('fct_activities') }}
    group by athlete_id, source, week_start
),

from_mart as (
    select athlete_id, source, week_start, sum(moving_seconds) as mart_seconds
    from {{ ref('weekly_training') }}
    group by athlete_id, source, week_start
)

select athlete_id, source, week_start, activity_seconds, mart_seconds
from from_activities
full join from_mart using (athlete_id, source, week_start)
where activity_seconds is distinct from mart_seconds
