-- F15.1: one row per city that Gold has listings for.

select
    c.city_id,
    c.city_name,
    c.country_code,
    c.country_name,
    c.region,
    c.currency
from {{ ref('stg_silver__cities') }} c
where c.city_id in (select city_id from {{ ref('fct_listing_snapshot') }})
