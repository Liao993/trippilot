-- F10.3 singular test: area must be a positive observation everywhere
-- Gold carries it. The F10.2 contract computes area only for accepted
-- boundaries, so a null, zero or negative value here means drift.

select
    'dim_neighbourhood' as model,
    city_id,
    neighbourhood_key as grain_key,
    area_sq_km
from {{ ref('dim_neighbourhood') }}
where area_sq_km is null or area_sq_km <= 0

union all

select
    'agg_neighbourhood_profile' as model,
    city_id,
    neighbourhood_key,
    area_sq_km
from {{ ref('agg_neighbourhood_profile') }}
where area_sq_km is null or area_sq_km <= 0
