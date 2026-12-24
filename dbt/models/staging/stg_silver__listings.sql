-- F10.1 staging projection of the validated Silver listings product;
-- extended in F10.3 with the Gold modelling fields and the stable
-- neighbourhood_key.
--
-- Grain: one row per (city_id, snapshot_date, listing_id). The composite
-- key is materialized as listing_snapshot_key so the uniqueness of the
-- validated product can be asserted with built-in dbt tests.
--
-- neighbourhood_key uses the F10.2 rule
-- concat_ws('|', city_id, lower(trim(neighbourhood_cleansed))), guarded
-- so a missing/blank cleansed name yields null rather than a malformed
-- key (the Gold relationships test then surfaces any such listing).
--
-- Deliberately excludes personal fields (host_name, host_about,
-- host_picture_url and every other host column): Gold keeps only the
-- analysis fields, per the build guide's data guardrails (4.3).

select
    city_id,
    snapshot_date,
    listing_id,
    neighbourhood_cleansed,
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
    -- Null when the file names no currency in its price details.
    nullif(
        regexp_extract(price_quote_raw, '"currency": *"([A-Z]{3})"', 1), ''
    ) as currency_in_file,
    concat_ws('|', city_id, snapshot_date, listing_id) as listing_snapshot_key,
    case
        when neighbourhood_cleansed is null or trim(neighbourhood_cleansed) = ''
            then null
        else concat_ws('|', city_id, lower(trim(neighbourhood_cleansed)))
    end as neighbourhood_key

from {{ source('silver', 'airbnb_listings_silver_validated') }}

{{ only_ready_cities() }}
