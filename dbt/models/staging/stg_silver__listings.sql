-- F10.1 staging projection of the validated Silver listings product;
-- extended in F10.3 with the Gold modelling fields and the stable
-- neighbourhood_key.
--
-- Grain: one row per (city_id, snapshot_date, listing_id). The composite
-- key is materialized as listing_snapshot_key so the uniqueness of the
-- validated product can be asserted with built-in dbt tests.
--
-- neighbourhood_key is concat_ws('|', city_id, lower(name)). A name listed in
-- several groups takes the group's key from the reference (ADR-017). A
-- missing/blank name yields null rather than a malformed key (the Gold
-- relationships test then surfaces any such listing).
--
-- Deliberately excludes personal fields (host_name, host_about,
-- host_picture_url and every other host column): Gold keeps only the
-- analysis fields, per the build guide's data guardrails (4.3).

with listings as (

select
    city_id,
    snapshot_date,
    listing_id,
    neighbourhood_cleansed,
    neighbourhood_group_cleansed,
    room_type,
    property_type,
    accommodates,
    bedrooms,
    beds,
    latitude,
    longitude,
    minimum_nights,
    availability_30,
    availability_365,
    price,
    currency,
    review_scores_rating,
    review_scores_cleanliness,
    review_scores_location,
    number_of_reviews,
    number_of_reviews_ltm,
    host_is_superhost,
    calculated_host_listings_count,
    validation_warning_reasons,
    price_quote_checkin_date,
    price_quote_checkout_date,
    has_kitchen,
    has_hair_dryer,
    pets_allowed,
    has_wifi,
    has_laundry,
    has_outdoor_space,
    -- Read item by item from the amenities list only, so "Park view" is not
    -- parking and "Smoke alarm" is not smoking (F15.1). False: not mentioned.
    coalesce(exists(
        from_json(amenities, 'array<string>'),
        x -> lower(x) rlike 'parking|garage|carport'
    ), false) as has_parking,
    coalesce(exists(
        from_json(amenities, 'array<string>'),
        x -> lower(x) rlike '^free .*(parking|garage|carport)'
    ), false) as has_free_parking,
    coalesce(exists(
        from_json(amenities, 'array<string>'),
        x -> lower(x) = 'smoking allowed'
    ), false) as smoking_allowed,
    -- The currency the file names in its price details: the code, or else the
    -- symbol before the price (some files give no code). Null when neither.
    coalesce(
        nullif(regexp_extract(price_quote_raw, '"currency": *"([A-Z]{3})"', 1), ''),
        case regexp_extract(price_quote_raw, '"price_string": *"(฿|Ft|KSh|Kč)', 1)
            when '฿' then 'THB'
            when 'Ft' then 'HUF'
            when 'KSh' then 'KES'
            when 'Kč' then 'CZK'
        end
    ) as currency_in_file,
    concat_ws('|', city_id, snapshot_date, listing_id) as listing_snapshot_key
from {{ source('silver', 'airbnb_listings_silver_validated') }}

{{ only_ready_cities() }}

),

-- Names listed in more than one group: only their key carries the group.
namesakes as (

    select city_id, snapshot_date, neighbourhood, neighbourhood_group,
        neighbourhood_key
    from {{ ref('stg_silver__neighbourhoods') }}
    where neighbourhood_key <> concat_ws('|', city_id, lower(neighbourhood))

)

select
    l.*,
    case
        when l.neighbourhood_cleansed is null or trim(l.neighbourhood_cleansed) = ''
            then null
        else coalesce(
            n.neighbourhood_key,
            concat_ws('|', l.city_id, lower(trim(l.neighbourhood_cleansed)))
        )
    end as neighbourhood_key

from listings l

left join namesakes n
    on l.city_id = n.city_id
    and l.snapshot_date = n.snapshot_date
    and lower(trim(l.neighbourhood_cleansed)) = lower(n.neighbourhood)
    and lower(coalesce(trim(l.neighbourhood_group_cleansed), ''))
        = lower(coalesce(n.neighbourhood_group, ''))
