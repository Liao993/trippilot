-- F10.3 Gold aggregate: city profile per snapshot.
--
-- Grain: one row per (city_id, snapshot_date). Listing-side metrics
-- aggregate the fact; the neighbourhood side comes from
-- dim_neighbourhood (the official list), so neighbourhood_count and
-- total_area_sq_km are the official counts, not the observed ones.
-- median_price follows the same priced-listings-only rule; shares are
-- always populated because every fact row contributes to them.

with listing_agg as (

    select
        city_id,
        snapshot_date,
        count(*) as listing_count,
        count(distinct neighbourhood_key) as neighbourhoods_with_listings,
        median(price) as median_price,
        avg(case when has_price then 0.0 else 1.0 end) as missing_price_share,
        avg(case when is_entire_home then 1.0 else 0.0 end) as entire_home_share,
        avg(review_scores_rating) as avg_review_score,
        avg(case when location_status = 'INSIDE' then 1.0 else 0.0 end)
            as inside_location_share,
        max(currency) as currency
    from {{ ref('fct_listing_snapshot') }}
    group by city_id, snapshot_date

),

neighbourhood_agg as (

    select
        city_id,
        count(*) as neighbourhood_count,
        sum(area_sq_km) as total_area_sq_km
    from {{ ref('dim_neighbourhood') }}
    group by city_id

)

select
    l.city_id,
    l.snapshot_date,
    l.listing_count,
    n.neighbourhood_count,
    l.neighbourhoods_with_listings,
    l.median_price,
    l.missing_price_share,
    l.entire_home_share,
    l.avg_review_score,
    l.inside_location_share,
    n.total_area_sq_km,
    l.currency

from listing_agg l

join neighbourhood_agg n
    on l.city_id = n.city_id
