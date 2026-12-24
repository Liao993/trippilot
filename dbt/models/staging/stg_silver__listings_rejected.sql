-- F13.2: only the slice key of the rejected rows, so they can be counted.

select
    city_id,
    snapshot_date

from {{ source('silver', 'airbnb_listings_silver_rejected') }}

{{ only_ready_cities() }}
