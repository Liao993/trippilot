-- F14 step 14: ten Toronto listings to check by hand. In Google Maps, paste
-- "latitude, longitude", right-click, "Measure distance", click the stop.
-- Spread over near and far, the same ten on every run. Open two of the links.

with listings as (
    select
        listing_id,
        latitude,
        longitude,
        nearest_stop_name,
        nearest_stop_distance_m,
        main_station_name,
        main_station_distance_m,
        airport_code,
        airport_distance_m,
        airport_transit_link,
        ntile(10) over (order by nearest_stop_distance_m, listing_id) as distance_group
    from trippilot_prod.gold.fct_listing_snapshot
    where city_id = 'toronto' and nearest_stop_distance_m is not null
)

select * except (distance_group)
from listings
qualify row_number() over (partition by distance_group order by listing_id) = 1
order by nearest_stop_distance_m;
