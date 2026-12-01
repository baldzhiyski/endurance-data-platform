{#
  Use a model's schema name as written. dbt's default would prefix it with the
  profile's schema, turning "marts" into "public_marts".
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name if custom_schema_name else target.schema }}
{%- endmacro %}
