-- F14.2: stations, tram stops and airports, one row each per city (ADR-018).

select
    city_id,
    snapshot_date,
    stop_key,
    stop_name,
    stop_type,
    iata_code,
    latitude,
    longitude,
    is_main_station,
    is_main_airport
from {{ source('silver', 'osm_stops_silver') }}
