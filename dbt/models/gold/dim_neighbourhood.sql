-- F10.3 Gold dimension: the official neighbourhood reference.
--
-- Grain: one row per (city_id, neighbourhood_key). Built from the F10.2
-- accepted neighbourhood Silver product (the official list, not from
-- listing names), so every official neighbourhood appears - including
-- any with zero listings. With more than one snapshot per city, the
-- latest snapshot wins deterministically.

with ranked as (

    select
        city_id,
        snapshot_date,
        neighbourhood_key,
        neighbourhood,
        neighbourhood_group,
        -- A boundary with no surface gives 0: unknown, never a divisor.
        nullif(area_sq_km, 0) as area_sq_km,
        row_number() over (
            partition by city_id, neighbourhood_key
            order by snapshot_date desc
        ) as recency_rank
    from {{ ref('stg_silver__neighbourhoods') }}

)

select
    city_id,
    neighbourhood_key,
    neighbourhood,
    neighbourhood_group,
    area_sq_km

from ranked
where recency_rank = 1
