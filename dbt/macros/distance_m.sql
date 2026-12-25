{# Straight line in whole metres; empty when a position is missing. Databricks only. #}
{% macro distance_m(lat_a, lon_a, lat_b, lon_b) -%}
cast(round(st_distancesphere(
    st_point({{ lon_a }}, {{ lat_a }}, 4326), st_point({{ lon_b }}, {{ lat_b }}, 4326)
)) as int)
{%- endmacro %}
