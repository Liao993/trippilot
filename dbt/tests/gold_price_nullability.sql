-- F10.3 singular test: prices are computed over priced listings only
-- and never filled. median_price / avg_price may be null only when the
-- group has no priced listing; the city profile's median follows the
-- same rule against its listing count. Returns violations; empty means
-- pass.

select
    'agg_neighbourhood_profile' as model,
    city_id,
    snapshot_date,
    neighbourhood_key as grain_key,
    priced_listing_count,
    median_price,
    avg_price
from {{ ref('agg_neighbourhood_profile') }}
where priced_listing_count > 0
  and (median_price is null or avg_price is null)

union all

select
    'agg_city_profile' as model,
    city_id,
    snapshot_date,
    cast(null as string) as grain_key,
    listing_count as priced_listing_count,
    median_price,
    median_price as avg_price
from {{ ref('agg_city_profile') }}
where listing_count > 0
  and median_price is null
