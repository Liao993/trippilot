-- F15.2: the metric view gives the same numbers as the Gold tables, for every
-- city and every neighbourhood of the newest data date. A row is a mismatch.

with latest as (

    select city_id, latest_snapshot_date as snapshot_date
    from {{ ref('dim_city') }}

),

city_metrics as (

    select
        city_id,
        measure(listing_count) as listing_count,
        measure(short_stay_price_share) as short_stay_price_share,
        measure(median_price_local) as median_price,
        measure(entire_home_share) as entire_home_share,
        measure(avg_review_score) as avg_review_score
    from {{ ref('listing_metrics') }}
    group by city_id

),

city_gold as (

    select a.*
    from {{ ref('agg_city_profile') }} a
    join latest l using (city_id, snapshot_date)

),

area_metrics as (

    select
        neighbourhood_key,
        measure(listing_count) as listing_count,
        measure(short_stay_price_share) as short_stay_price_share,
        measure(median_price_local) as median_price,
        measure(entire_home_share) as entire_home_share,
        measure(avg_review_score) as avg_review_score
    from {{ ref('listing_metrics') }}
    where neighbourhood_key is not null
    group by neighbourhood_key

),

area_gold as (

    select a.*
    from {{ ref('agg_neighbourhood_profile') }} a
    join latest l using (city_id, snapshot_date)
    -- The view has no row for an area without listings.
    where a.listing_count > 0

)

select coalesce(g.city_id, m.city_id) as problem
from city_gold g
full outer join city_metrics m on g.city_id = m.city_id
where not (
    g.listing_count <=> m.listing_count
    and coalesce(abs(g.short_stay_price_listing_count / g.listing_count
        - m.short_stay_price_share) < 0.0001, false)
    and coalesce(abs(g.median_price - m.median_price) < 0.005,
        g.median_price is null and m.median_price is null)
    and coalesce(abs(g.entire_home_share - m.entire_home_share) < 0.000001,
        g.entire_home_share is null and m.entire_home_share is null)
    and coalesce(abs(g.avg_review_score - m.avg_review_score) < 0.000001,
        g.avg_review_score is null and m.avg_review_score is null)
)

union all

select coalesce(g.neighbourhood_key, m.neighbourhood_key)
from area_gold g
full outer join area_metrics m on g.neighbourhood_key = m.neighbourhood_key
where not (
    g.listing_count <=> m.listing_count
    and coalesce(abs(g.short_stay_price_listing_count / g.listing_count
        - m.short_stay_price_share) < 0.0001, false)
    and coalesce(abs(g.median_price - m.median_price) < 0.005,
        g.median_price is null and m.median_price is null)
    and coalesce(abs(g.entire_home_share - m.entire_home_share) < 0.000001,
        g.entire_home_share is null and m.entire_home_share is null)
    and coalesce(abs(g.avg_review_score - m.avg_review_score) < 0.000001,
        g.avg_review_score is null and m.avg_review_score is null)
)
