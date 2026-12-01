-- One row per athlete. Example: athlete_id=1, athlete_name='Demo athlete', timezone='Europe/Berlin'

select
    id as athlete_id,
    name as athlete_name,
    timezone
from {{ source('app', 'athletes') }}
