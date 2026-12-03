-- F10.3 singular test: the neighbourhood profile's declared key
-- (city_id, snapshot_date, neighbourhood_key) must be unique - one row
-- per official neighbourhood per city snapshot.

select
    city_id,
    snapshot_date,
    neighbourhood_key,
    count(*) as row_count
from {{ ref('agg_neighbourhood_profile') }}
group by city_id, snapshot_date, neighbourhood_key
having count(*) > 1
