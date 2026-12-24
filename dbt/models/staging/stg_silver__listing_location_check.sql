-- F10.3 staging projection of the F10.2 listing location-check product.
--
-- Grain: one row per validated listing (city_id, snapshot_date, listing_id).
-- The F10.2 status is renamed to location_status for the Gold fact. The
-- check is a warning product by contract: it never modified or filtered
-- the F09 listings tables, and this projection changes nothing either.

select
    city_id,
    snapshot_date,
    listing_id,
    status as location_status

from {{ source('silver', 'airbnb_listing_location_check') }}

{{ only_ready_cities() }}
