-- F10.3 singular test: every *_share column in the Gold aggregates is
-- populated and between 0 and 1. Shares are coalesced to 0 for
-- zero-listing neighbourhoods by design, so a null share is also a
-- failure. Returns violating rows; empty means pass.

select
    city_id,
    snapshot_date,
    neighbourhood_key as grain_key,
    'agg_neighbourhood_profile.entire_home_share' as share_column,
    entire_home_share as share_value
from {{ ref('agg_neighbourhood_profile') }}
where entire_home_share is null or entire_home_share < 0 or entire_home_share > 1

union all

select
    city_id,
    snapshot_date,
    neighbourhood_key,
    'agg_neighbourhood_profile.private_room_share',
    private_room_share
from {{ ref('agg_neighbourhood_profile') }}
where private_room_share is null or private_room_share < 0 or private_room_share > 1

union all

select
    city_id,
    snapshot_date,
    neighbourhood_key,
    'agg_neighbourhood_profile.outside_stated_share',
    outside_stated_share
from {{ ref('agg_neighbourhood_profile') }}
where outside_stated_share is null or outside_stated_share < 0 or outside_stated_share > 1

union all

select
    city_id,
    snapshot_date,
    cast(null as string) as grain_key,
    'agg_city_profile.missing_price_share',
    missing_price_share
from {{ ref('agg_city_profile') }}
where missing_price_share is null or missing_price_share < 0 or missing_price_share > 1

union all

select
    city_id,
    snapshot_date,
    cast(null as string),
    'agg_city_profile.entire_home_share',
    entire_home_share
from {{ ref('agg_city_profile') }}
where entire_home_share is null or entire_home_share < 0 or entire_home_share > 1

union all

select
    city_id,
    snapshot_date,
    cast(null as string),
    'agg_city_profile.inside_location_share',
    inside_location_share
from {{ ref('agg_city_profile') }}
where inside_location_share is null or inside_location_share < 0 or inside_location_share > 1
