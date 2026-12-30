-- F10.3 Gold aggregate: neighbourhood profile per city snapshot.
--
-- Grain: one row per (city_id, snapshot_date, neighbourhood_key).
-- The base is dim_neighbourhood crossed with the observed city
-- snapshots, so every official neighbourhood appears - including those
-- with zero listings (listing_count 0, shares 0, prices null).
--
-- Price rules: median/average count only prices quoted for stays under
-- 28 nights (F15.1) and are never filled; they are null exactly when no
-- listing in the neighbourhood has such a price. Shares are
-- coalesced to 0 for zero-listing neighbourhoods so every *_share is
-- populated and within [0, 1].

with city_snapshots as (

    select distinct city_id, snapshot_date, currency
    from {{ ref('fct_listing_snapshot') }}

),

base as (

    select
        d.city_id,
        s.snapshot_date,
        d.neighbourhood_key,
        d.neighbourhood,
        d.neighbourhood_group,
        d.area_sq_km,
        s.currency
    from {{ ref('dim_neighbourhood') }} d
    join city_snapshots s
        on d.city_id = s.city_id

),

per_neighbourhood as (

    select
        city_id,
        snapshot_date,
        neighbourhood_key,
        count(*) as listing_count,
        count(price) as priced_listing_count,
        count_if(has_short_stay_price) as short_stay_price_listing_count,
        median(case when has_short_stay_price then price end) as median_price,
        avg(case when has_short_stay_price then price end) as avg_price,
        avg(case when room_type = 'Entire home/apt' then 1.0 else 0.0 end)
            as entire_home_share,
        avg(case when room_type = 'Private room' then 1.0 else 0.0 end)
            as private_room_share,
        avg(review_scores_rating) as avg_review_score,
        sum(number_of_reviews) as total_reviews,
        avg(case when location_status = 'OUTSIDE_STATED' then 1.0 else 0.0 end)
            as outside_stated_share
    from {{ ref('fct_listing_snapshot') }}
    group by city_id, snapshot_date, neighbourhood_key

)

select
    b.city_id,
    b.snapshot_date,
    b.neighbourhood_key,
    b.neighbourhood,
    b.neighbourhood_group,
    b.area_sq_km,
    coalesce(p.listing_count, 0) as listing_count,
    coalesce(p.priced_listing_count, 0) as priced_listing_count,
    coalesce(p.short_stay_price_listing_count, 0) as short_stay_price_listing_count,
    p.median_price,
    p.avg_price,
    coalesce(p.entire_home_share, 0.0) as entire_home_share,
    coalesce(p.private_room_share, 0.0) as private_room_share,
    p.avg_review_score,
    coalesce(p.total_reviews, 0) as total_reviews,
    coalesce(p.listing_count, 0) / b.area_sq_km as listings_per_sq_km,
    coalesce(p.outside_stated_share, 0.0) as outside_stated_share,
    b.currency

from base b

left join per_neighbourhood p
    on b.city_id = p.city_id
    and b.snapshot_date = p.snapshot_date
    and b.neighbourhood_key = p.neighbourhood_key
