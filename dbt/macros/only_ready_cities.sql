{# A city that failed on the way is left out of Gold, never half loaded. #}
{% macro only_ready_cities() %}
where (city_id, snapshot_date) in (
    select city, snapshot_date
    from {{ source('bronze', 'load_log') }}
    where dataset = 'ready' and status = 'success'
)
{% endmacro %}
