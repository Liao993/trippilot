{{ config(materialized='metric_view', persist_docs={'relation': false, 'columns': false}) }}
version: 1.1
comment: >-
  The one definition of each TripPilot number (F15.2), from Airbnb listings seen
  on one date per city. Always show listing_count beside an answer. In a ranking
  of areas, leave out areas with fewer than 20 listings (for a price ranking, 20
  listings with a short-stay price); do this after grouping, it is not a filter.
  CAD prices are approximate, US Treasury rate
  of 30 September 2026. Stations © OpenStreetMap contributors, ODbL.
source: {{ ref('fct_listing_snapshot') }}
filter: source.snapshot_date = dim_c.latest_snapshot_date
joins:
  - name: dim_c
    source: {{ ref('dim_city') }}
    "on": source.city_id = dim_c.city_id
  - name: dim_area
    source: {{ ref('dim_neighbourhood') }}
    "on": source.neighbourhood_key = dim_area.neighbourhood_key

dimensions:
  - name: city_id
    expr: source.city_id
    comment: City key, e.g. clark-county-nv. Filter by city_name when a person names a city.
    synonyms: [city key]
  - name: city_name
    expr: dim_c.city_name
    comment: City to show, e.g. Las Vegas.
    synonyms: [city, town]
  - name: country_name
    expr: dim_c.country_name
    comment: Country of the city.
    synonyms: [country]
  - name: region
    expr: dim_c.region
    comment: State, province or region of the city.
    synonyms: [state, province]
  - name: neighbourhood_key
    expr: source.neighbourhood_key
    comment: Unique neighbourhood key, city and area. Group by it when two areas share a name.
    synonyms: [area key]
  - name: neighbourhood
    expr: dim_area.neighbourhood
    comment: Official neighbourhood name. Names repeat between cities, so group with city_name.
    synonyms: [area, district, neighborhood]
  - name: neighbourhood_group
    expr: dim_area.neighbourhood_group
    comment: Larger district the neighbourhood belongs to; empty in most cities.
    synonyms: [borough]
  - name: room_type
    expr: room_type
    comment: "Entire home/apt, Private room, Hotel room or Shared room."
    synonyms: [type of place]
  - name: accommodates
    expr: accommodates
    comment: >-
      Number of guests the listing takes. A place for a group of N people needs
      accommodates >= N.
    synonyms: [guests, people]
  - name: bedrooms
    expr: bedrooms
    comment: Number of bedrooms.
    synonyms: [number of bedrooms]
  - name: short_stay_price_cad
    expr: case when has_short_stay_price then price_cad end
    comment: "Unit: CAD per night. Price quoted for a stay under 28 nights, approximate (rate of 30 September 2026). Empty otherwise."
    synonyms: [price of one listing, price filter]
  - name: has_short_stay_price
    expr: has_short_stay_price
    comment: Whether the listing has a price quoted for a stay under 28 nights.
    synonyms: [has a nightly price]
  - name: stay_length
    expr: >-
      case when price is null then 'no price'
      when price_quote_nights < 28 then 'short'
      when price_quote_nights >= 28 then 'monthly'
      else 'unknown length' end
    comment: >-
      Length of the stay the price was quoted for: short (under 28 nights),
      monthly (28 nights or more), no price, or unknown length (a price without
      dates).
    synonyms: [long stay, short stay, quote length]
  - name: review_scores_rating
    expr: review_scores_rating
    comment: Review score of the listing, 0 to 5; empty without reviews.
    synonyms: [review score of a listing]
  - name: nearest_stop_distance_m
    expr: nearest_stop_distance_m
    comment: "Unit: metres. Straight line to the nearest train, subway or tram stop."
    synonyms: [distance to a stop]
  - name: nearest_stop_type
    expr: nearest_stop_type
    comment: Type of the nearest stop, station, halt or tram_stop.
    synonyms: [stop type]
  - name: is_superhost
    expr: host_is_superhost
    comment: Whether the host is a superhost.
    synonyms: [superhost]
  - name: has_kitchen
    expr: has_kitchen
    comment: Kitchen mentioned. False means not mentioned, never no.
    synonyms: [kitchen, can cook]
  - name: has_hair_dryer
    expr: has_hair_dryer
    comment: Hair dryer mentioned. False means not mentioned, never no.
    synonyms: [hair dryer]
  - name: pets_allowed
    expr: pets_allowed
    comment: Pets mentioned as allowed. False means not mentioned, never no.
    synonyms: [dogs, cats, pet friendly]
  - name: has_wifi
    expr: has_wifi
    comment: Wifi mentioned. False means not mentioned, never no.
    synonyms: [internet]
  - name: has_laundry
    expr: has_laundry
    comment: Washer or laundry mentioned. False means not mentioned, never no.
    synonyms: [washer, washing machine]
  - name: has_outdoor_space
    expr: has_outdoor_space
    comment: Balcony, patio or garden mentioned. False means not mentioned, never no.
    synonyms: [balcony, garden]
  - name: has_parking
    expr: has_parking
    comment: Parking, garage or carport listed. False means not mentioned, never no.
    synonyms: [parking, garage]
  - name: has_free_parking
    expr: has_free_parking
    comment: Free parking listed, also free street parking. False means not mentioned, never no.
    synonyms: [free parking]
  - name: smoking_allowed
    expr: smoking_allowed
    comment: Smoking listed as allowed. False means not mentioned, never no.
    synonyms: [can smoke, smokers]
  - name: currency
    expr: source.currency
    comment: >-
      ISO code of the local currency of the listing. A city has one currency, so
      never filter on it when a city is named.
    synonyms: [money, currency code]
  - name: snapshot_date
    expr: source.snapshot_date
    comment: Date of the source data. One date per city, the newest.
    synonyms: [data date]

measures:
  - name: listing_count
    expr: count(1)
    comment: >-
      Unit: listings. Places on the site on the data date. Not the number of
      homes really rented out, and says nothing about free dates.
    synonyms: [how many places, supply, number of listings]
  - name: short_stay_price_share
    expr: avg(case when has_short_stay_price then 1.0 else 0.0 end)
    comment: >-
      Unit: share from 0 to 1. Listings with a price for a stay under 28 nights,
      of all listings. Below 0.20, warn that price answers rest on few listings.
    synonyms: [price coverage, share with a price]
    format: {type: percentage}
  - name: median_price_cad
    expr: median(case when has_short_stay_price then price_cad end)
    comment: >-
      Unit: CAD per night. Empty if filtered to monthly stays: use
      monthly_median_price_cad there. Middle asking price for a stay under 28 nights, after
      discounts, approximate (rate of 30 September 2026). Stays start on
      different days; no cleaning fee, and tax only for some listings. The metric
      to compare or rank which cities or areas are cheap or cheapest.
    synonyms: [typical price, usual cost, price per night]
    format: {type: currency, currency_code: CAD}
  - name: median_price_local
    expr: >-
      case when count(distinct currency) = 1
      then median(case when has_short_stay_price then price end) end
    comment: >-
      Unit: local currency per night. Middle short-stay price as published. Empty
      when the selection mixes currencies. Group by currency too and name it with
      the number.
    synonyms: [price in local currency]
  - name: low_price_cad
    expr: percentile(case when has_short_stay_price then price_cad end, 0.25)
    comment: >-
      Unit: CAD per night. A quarter of the short-stay prices cost this or less.
      Not the cheapest place, and not for finding cheap areas or cities (use
      median_price_cad). Use with high_price_cad for a price range. Approximate
      (rate of 30 September 2026).
    synonyms: [budget price, cheap end]
    format: {type: currency, currency_code: CAD}
  - name: high_price_cad
    expr: percentile(case when has_short_stay_price then price_cad end, 0.75)
    comment: >-
      Unit: CAD per night. A quarter of the short-stay prices cost this or more.
      Not the most expensive place. Approximate (rate of 30 September 2026).
    synonyms: [expensive end, upper price]
    format: {type: currency, currency_code: CAD}
  - name: entire_home_share
    expr: avg(case when is_entire_home then 1.0 else 0.0 end)
    comment: >-
      Unit: share from 0 to 1. Listings where you book the whole place, of all
      listings. Says nothing about size.
    synonyms: [whole apartments, whole homes]
    format: {type: percentage}
  - name: avg_review_score
    expr: avg(review_scores_rating)
    comment: >-
      Unit: score from 0 to 5. Average over listings with reviews; a listing with
      one review counts as much as one with 500. In a ranking, count only
      listings with a review score towards the 20.
    synonyms: [rating, best reviewed]
  - name: median_stop_distance_m
    expr: median(nearest_stop_distance_m)
    comment: >-
      Unit: metres. Middle straight-line distance to the nearest train, subway or
      tram stop. No bus stops, not the real walk; empty in a city without rail.
    synonyms: [close to the subway, distance to a station]
  - name: near_stop_share
    expr: >-
      count_if(nearest_stop_distance_m <= 500) /
      nullif(count_if(latitude is not null and longitude is not null
      and stops_status is not null), 0)
    comment: >-
      Unit: share from 0 to 1. Listings within 500 m in a straight line of a
      train, subway or tram stop, of those with a map position. 0 in a city without rail,
      which may still have good buses.
    synonyms: [good transit area, near a station]
    format: {type: percentage}
  - name: median_airport_distance_m
    expr: median(airport_distance_m)
    comment: >-
      Unit: metres. Middle straight-line distance to the city's main airport, not
      travel time. Hawaii and Tasmania are whole regions, so one airport misleads
      there: a place on Maui is measured to Honolulu.
    synonyms: [close to the airport, distance to the airport]
  - name: monthly_median_price_cad
    expr: median(case when price_quote_nights >= 28 then price_cad end)
    comment: >-
      Unit: CAD per night. Middle price of listings quoted for 28 nights or more,
      approximate (rate of 30 September 2026). These are other listings than the
      short-stay price, so the difference is not the discount one place gives for
      a month. Show listing_count of stay_length = monthly beside it, and rank
      only areas with 20 such listings or more.
    synonyms: [monthly stay price, long stay price, digital nomad price]
    format: {type: currency, currency_code: CAD}
