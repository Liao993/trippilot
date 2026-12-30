-- F15.1: one row per airport of a city that Gold has listings for, from the
-- airports of config/transport.yml that are on the map. The main one is the
-- first of the list. (c) OpenStreetMap contributors, ODbL.

select
    city_id,
    iata_code,
    stop_name as airport_name,
    latitude,
    longitude,
    is_main_airport
from {{ ref('stg_silver__stops') }}
where stop_type = 'airport'
    and city_id in (select city_id from {{ ref('fct_listing_snapshot') }})
