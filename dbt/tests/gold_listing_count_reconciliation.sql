-- F10.3 singular test: listing-count reconciliation across Gold.
--
-- For every (city_id, snapshot_date): the sum of
-- agg_neighbourhood_profile.listing_count must equal the
-- fct_listing_snapshot row count and the agg_city_profile.listing_count.
-- Any drift (a listing lost to a null neighbourhood_key, a dropped
-- group) surfaces here. Driving from the fact makes the check complete
-- in both directions for city snapshots that have listings.

with agg_neighbourhood as (

    select city_id, snapshot_date, sum(listing_count) as summed_listings
    from {{ ref('agg_neighbourhood_profile') }}
    group by city_id, snapshot_date

),

city as (

    select city_id, snapshot_date, listing_count
    from {{ ref('agg_city_profile') }}

)

select
    f.city_id,
    f.snapshot_date,
    f.fct_rows,
    coalesce(a.summed_listings, -1) as summed_neighbourhood_listings,
    coalesce(c.listing_count, -1) as city_listing_count

from (
    select city_id, snapshot_date, count(*) as fct_rows
    from {{ ref('fct_listing_snapshot') }}
    group by city_id, snapshot_date
) f

left join agg_neighbourhood a
    on f.city_id = a.city_id
    and f.snapshot_date = a.snapshot_date

left join city c
    on f.city_id = c.city_id
    and f.snapshot_date = c.snapshot_date

where coalesce(a.summed_listings, -1) <> f.fct_rows
   or coalesce(c.listing_count, -1) <> f.fct_rows
