-- F15.1: one row per city that Gold has listings for. latest_snapshot_date is
-- the data date the metric view reads (F15.2).

with cities as (

    select city_id, max(snapshot_date) as latest_snapshot_date
    from {{ ref('fct_listing_snapshot') }}
    group by city_id

)

select
    c.city_id,
    c.city_name,
    c.country_code,
    c.country_name,
    c.region,
    c.currency,
    f.latest_snapshot_date
from {{ ref('stg_silver__cities') }} c
join cities f
    on c.city_id = f.city_id
