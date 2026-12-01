{#
  Fails for timestamps more than a day ahead of the database clock. A day of
  slack covers clocks and timezones that are slightly off; a run "starting"
  next month is a broken device date.
#}
{% test not_in_future(model, column_name) %}
select *
from {{ model }}
where {{ column_name }} > now() + interval '1 day'
{% endtest %}
