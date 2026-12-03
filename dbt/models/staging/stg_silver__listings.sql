-- F10.1 staging projection of the validated Silver listings product.
--
-- Grain: one row per (city_id, snapshot_date, listing_id). The composite
-- key is materialized as listing_snapshot_key so the uniqueness of the
-- validated product can be asserted with built-in dbt tests.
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
    accommodates,
    bedrooms,
    price,
    currency,
    review_scores_rating,
    number_of_reviews,
    concat_ws('|', city_id, snapshot_date, listing_id) as listing_snapshot_key

from {{ source('silver', 'airbnb_listings_silver_validated') }}
