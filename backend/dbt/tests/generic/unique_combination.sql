{#
  Fails for every combination of the columns that occurs more than once.
    unique_combination(columns=[athlete_id, source, source_id])
    -> fails if one Strava activity is in the table twice
#}
{% test unique_combination(model, columns) %}
select {{ columns | join(', ') }}, count(*) as copies
from {{ model }}
group by {{ columns | join(', ') }}
having count(*) > 1
{% endtest %}
