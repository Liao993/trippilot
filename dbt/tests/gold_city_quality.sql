-- F13.2: one quality row per city and date, and every share between 0 and 1.

select city_id, snapshot_date
from {{ ref('agg_city_quality') }}
group by city_id, snapshot_date
having count(*) > 1
    or min(priced_share) < 0 or max(priced_share) > 1
    or min(extreme_price_share) < 0 or max(extreme_price_share) > 1
    or min(inside_location_share) < 0 or max(inside_location_share) > 1
    or min(no_review_score_share) < 0 or max(no_review_score_share) > 1
