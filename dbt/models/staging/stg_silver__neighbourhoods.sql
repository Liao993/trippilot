-- F10.3 staging projection of the F10.2 neighbourhood reference Silver
-- product.
--
-- Grain: one row per (city_id, snapshot_date, neighbourhood) - the F10.2
-- accepted product's declared grain. The boundary GeoJSON is deliberately
-- not projected (Gold consumes the derived area only); lineage columns
-- stay in Silver.

select
    city_id,
    snapshot_date,
    neighbourhood,
    neighbourhood_key,
    neighbourhood_group,
    area_sq_km

from {{ source('silver', 'airbnb_neighbourhoods_silver') }}

{{ only_ready_cities() }}
