-- F10.3 Gold fact: one observation row per listing snapshot.
--
-- Grain: one row per listing_snapshot_key
-- (concat_ws('|', city_id, snapshot_date, listing_id)) - the validated
-- Silver product's grain. Attributes come from the staging projection
-- of the validated listings; the F10.2 location check contributes
-- location_status through a left join (its key matches the fact's
-- grain, so the not_null test on location_status asserts full
-- coverage).
--
-- Excluded by design, per the build guide's guardrails: every personal
-- host field (host_name, host_about, host_picture_url, host_url,
-- host_id and the rest) never leaves Silver, and the modelled
-- estimates estimated_occupancy_l365d / estimated_revenue_l365d are
-- not observations, so they are not carried into Gold.

with listings as (

select
    l.listing_snapshot_key,
    l.city_id,
    l.snapshot_date,
    l.listing_id,
    l.neighbourhood_cleansed,
    l.neighbourhood_key,
    l.room_type,
    l.property_type,
    l.accommodates,
    l.bedrooms,
    l.beds,
    l.latitude,
    l.longitude,
    l.minimum_nights,
    l.availability_30,
    l.availability_365,
    l.number_of_reviews,
    l.number_of_reviews_ltm,
    l.review_scores_rating,
    l.review_scores_cleanliness,
    l.review_scores_location,
    l.host_is_superhost,
    l.calculated_host_listings_count,
    l.validation_warning_reasons,
    l.price,
    l.currency,
    l.room_type = 'Entire home/apt' as is_entire_home,
    l.price is not null as has_price,
    -- Each price is a quote for one stay. Its length decides whether it is a
    -- price for a normal stay or a monthly one (under 28 nights, F15.1).
    datediff(l.price_quote_checkout_date, l.price_quote_checkin_date)
        as price_quote_nights,
    coalesce(
        l.price is not null
            and datediff(l.price_quote_checkout_date, l.price_quote_checkin_date) < 28,
        false
    ) as has_short_stay_price,
    -- Approximate: one fixed Treasury rate per currency. CAD per US dollar over
    -- units of the local currency per US dollar.
    cast(
        l.price * cad.units_per_usd / r.units_per_usd as decimal(14, 2)
    ) as price_cad,
    l.has_kitchen,
    l.has_hair_dryer,
    l.pets_allowed,
    l.has_wifi,
    l.has_laundry,
    l.has_outdoor_space,
    l.has_parking,
    l.has_free_parking,
    l.smoking_allowed,
    lc.location_status

from {{ ref('stg_silver__listings') }} l

left join {{ ref('stg_silver__listing_location_check') }} lc
    on l.city_id = lc.city_id
    and l.snapshot_date = lc.snapshot_date
    and l.listing_id = lc.listing_id

left join {{ ref('exchange_rates') }} r
    on l.currency = r.currency

left join {{ ref('exchange_rates') }} cad
    on cad.currency = 'CAD'

),

stops as (

    select * from {{ ref('stg_silver__stops') }}

),

-- The main airport and main station, one row per city with a stops file.
city_transport as (

    select
        city_id,
        count_if(stop_type <> 'airport') as stop_count,
        max(case when is_main_airport then iata_code end) as airport_code,
        max(case when is_main_airport then latitude end) as airport_latitude,
        max(case when is_main_airport then longitude end) as airport_longitude,
        max(case when is_main_station then stop_name end) as main_station_name,
        max(case when is_main_station then latitude end) as station_latitude,
        max(case when is_main_station then longitude end) as station_longitude
    from stops
    group by city_id

),

-- Every listing against every stop of its city; min_by keeps the closest
-- without sorting the pairs (ADR-018, plan: a grid only if this is slow).
nearest as (

    select
        listing_snapshot_key,
        -- One pick for name and type; the key breaks ties the same way each run.
        min_by(struct(stop_name, stop_type), struct(distance_m, stop_key)) as stop,
        min(distance_m) as nearest_stop_distance_m
    from (
        select
            l.listing_snapshot_key,
            s.stop_key,
            s.stop_name,
            s.stop_type,
            {{ distance_m('l.latitude', 'l.longitude', 's.latitude', 's.longitude') }}
                as distance_m
        from listings l
        join stops s
            on s.city_id = l.city_id
            and s.stop_type <> 'airport'
        where l.latitude is not null and l.longitude is not null
    )
    group by listing_snapshot_key

)

-- Distances are straight lines in metres. Airbnb moves a listing's position a
-- little, so they are approximate. © OpenStreetMap contributors, ODbL.
select
    l.*,
    case
        when t.city_id is null then null
        when t.stop_count = 0 then 'none found'
        else 'found'
    end as stops_status,
    n.stop.stop_name as nearest_stop_name,
    n.stop.stop_type as nearest_stop_type,
    n.nearest_stop_distance_m,
    t.main_station_name,
    {{ distance_m('l.latitude', 'l.longitude', 't.station_latitude', 't.station_longitude') }}
        as main_station_distance_m,
    t.airport_code,
    {{ distance_m('l.latitude', 'l.longitude', 't.airport_latitude', 't.airport_longitude') }}
        as airport_distance_m,
    case
        when l.latitude is not null and l.longitude is not null and t.airport_code is not null
            then concat(
                'https://www.google.com/maps/dir/?api=1&travelmode=transit',
                '&origin=', t.airport_latitude, ',', t.airport_longitude,
                '&destination=', l.latitude, ',', l.longitude
            )
    end as airport_transit_link

from listings l

left join nearest n
    on l.listing_snapshot_key = n.listing_snapshot_key

left join city_transport t
    on l.city_id = t.city_id
