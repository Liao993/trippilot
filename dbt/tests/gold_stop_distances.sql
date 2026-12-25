-- No negative distance, and a placed listing in a city with stops has one.
select listing_snapshot_key
from {{ ref('fct_listing_snapshot') }}
where least(nearest_stop_distance_m, main_station_distance_m, airport_distance_m) < 0
    or (
        stops_status = 'found'
        and latitude is not null
        and longitude is not null
        and nearest_stop_distance_m is null
    )
