-- F15.1: the city list the job writes from config/city_registry.yml.

select
    city_id,
    city_name,
    country_code,
    country_name,
    region,
    currency
from {{ source('silver', 'cities') }}
