-- The athlete dimension: who trains and in which timezone their days are counted.

select
    athlete_id,
    athlete_name,
    timezone
from {{ ref('stg_athletes') }}
