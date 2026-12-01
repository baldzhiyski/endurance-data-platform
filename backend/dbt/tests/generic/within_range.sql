{#
  Fails for every row where the column lies outside [min_value, max_value].
  Missing values (null) pass: "no heart rate recorded" is allowed.
    within_range(min_value=25, max_value=250) on average_heart_rate_bpm
    -> 142 passes, null passes, 400 fails
#}
{% test within_range(model, column_name, min_value, max_value) %}
select *
from {{ model }}
where {{ column_name }} < {{ min_value }}
   or {{ column_name }} > {{ max_value }}
{% endtest %}
