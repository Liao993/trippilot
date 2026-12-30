-- Prices count short stays only (F15.1): a median or average is there when a
-- group has a short-stay price, and empty when it has none. Returns violations.

select
    'agg_neighbourhood_profile' as model,
    city_id,
    snapshot_date,
    neighbourhood_key as grain_key,
    short_stay_price_listing_count,
    median_price
from {{ ref('agg_neighbourhood_profile') }}
where (short_stay_price_listing_count > 0) <> (median_price is not null)
    or (short_stay_price_listing_count > 0) <> (avg_price is not null)

union all

select
    'agg_city_profile',
    city_id,
    snapshot_date,
    cast(null as string),
    short_stay_price_listing_count,
    median_price
from {{ ref('agg_city_profile') }}
where (short_stay_price_listing_count > 0) <> (median_price is not null)
