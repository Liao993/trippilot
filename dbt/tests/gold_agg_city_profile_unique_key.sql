-- F10.3 singular test: the city profile's declared key
-- (city_id, snapshot_date) must be unique - one row per city snapshot.

select
    city_id,
    snapshot_date,
    count(*) as row_count
from {{ ref('agg_city_profile') }}
group by city_id, snapshot_date
having count(*) > 1
