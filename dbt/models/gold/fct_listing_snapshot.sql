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
    lc.location_status

from {{ ref('stg_silver__listings') }} l

left join {{ ref('stg_silver__listing_location_check') }} lc
    on l.city_id = lc.city_id
    and l.snapshot_date = lc.snapshot_date
    and l.listing_id = lc.listing_id
