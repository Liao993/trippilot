-- F13.2: data quality per city and date, so cities can be compared.
-- Totals and shares only, never rows. A price is "extreme" when it is more
-- than 10 times the city's own median, so the rule works in every currency.

with listings as (

    select
        city_id,
        snapshot_date,
        listing_id,
        price,
        currency,
        currency_in_file,
        review_scores_rating,
        median(price) over (partition by city_id, snapshot_date) as median_price
    from {{ ref('stg_silver__listings') }}

),

listing_agg as (

    select
        l.city_id,
        l.snapshot_date,
        max(l.currency) as currency,
        count(*) as listing_count,
        avg(case when l.price is null then 0.0 else 1.0 end) as priced_share,
        -- Of the priced listings; null when a city has no price at all.
        avg(case
            when l.price is null then null
            when l.price > 10 * l.median_price then 1.0
            else 0.0
        end) as extreme_price_share,
        case
            when count(l.currency_in_file) = 0 then 'unknown'
            when count_if(l.currency_in_file <> l.currency) > 0 then 'no'
            else 'yes'
        end as currency_match,
        avg(case when c.location_status = 'INSIDE' then 1.0 else 0.0 end)
            as inside_location_share,
        avg(case when l.review_scores_rating is null then 1.0 else 0.0 end)
            as no_review_score_share
    from listings l
    left join {{ ref('stg_silver__listing_location_check') }} c
        on l.city_id = c.city_id
        and l.snapshot_date = c.snapshot_date
        and l.listing_id = c.listing_id
    group by l.city_id, l.snapshot_date

),

neighbourhoods as (

    select city_id, snapshot_date, count(*) as neighbourhood_count
    from {{ ref('stg_silver__neighbourhoods') }}
    group by city_id, snapshot_date

),

rejected as (

    select city_id, snapshot_date, count(*) as rejected_count
    from {{ ref('stg_silver__listings_rejected') }}
    group by city_id, snapshot_date

)

select
    l.city_id,
    l.snapshot_date,
    l.listing_count,
    n.neighbourhood_count,
    coalesce(r.rejected_count, 0) as rejected_count,
    l.priced_share,
    l.extreme_price_share,
    l.currency,
    l.currency_match,
    l.inside_location_share,
    l.no_review_score_share,
    concat(year(l.snapshot_date), '-Q', quarter(l.snapshot_date))
        = '{{ var("quarter") }}' as in_chosen_quarter

from listing_agg l

left join neighbourhoods n
    on l.city_id = n.city_id
    and l.snapshot_date = n.snapshot_date

left join rejected r
    on l.city_id = r.city_id
    and l.snapshot_date = r.snapshot_date
