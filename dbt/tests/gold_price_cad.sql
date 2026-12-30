-- A priced listing without a price in CAD has no rate for its currency, and
-- fails the release (F15.1). Also: no airport and no city left without a row.

select city_id, listing_snapshot_key as problem
from {{ ref('fct_listing_snapshot') }}
where price is not null and price_cad is null

union all

select distinct f.city_id, 'no row in dim_city'
from {{ ref('fct_listing_snapshot') }} f
left anti join {{ ref('dim_city') }} d
    on f.city_id = d.city_id

union all

select city_id, concat('duplicate airport ', iata_code)
from {{ ref('dim_airport') }}
group by city_id, iata_code
having count(*) > 1
