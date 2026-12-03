{# F10.4: staging models declare +schema: staging and must land in the
   plain "staging" schema of the target's catalog. dbt's default
   generate_schema_name would concatenate target.schema with the custom
   name ("gold_staging"), so the macro overrides that case: an explicit
   "staging" stays exactly "staging"; any other custom schema keeps the
   default concatenation; models without a custom schema (all Gold
   models) keep target.schema (gold). #}

{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- elif custom_schema_name | trim == 'staging' -%}
        staging
    {%- else -%}
        {{ target.schema }}_{{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}