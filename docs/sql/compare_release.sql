-- F12 step 14c: does production give the same Gold results as before?
-- Run in the Databricks SQL editor. Every row must show 0 and 0.
WITH differences AS (
  SELECT 'fct_listing_snapshot' AS table_name,
    (SELECT count(*) FROM (SELECT * FROM trippilot_prod.gold.fct_listing_snapshot
      EXCEPT ALL SELECT * FROM trippilot_test.reference.fct_listing_snapshot)) AS only_in_production,
    (SELECT count(*) FROM (SELECT * FROM trippilot_test.reference.fct_listing_snapshot
      EXCEPT ALL SELECT * FROM trippilot_prod.gold.fct_listing_snapshot)) AS missing_in_production
  UNION ALL
  SELECT 'dim_neighbourhood',
    (SELECT count(*) FROM (SELECT * FROM trippilot_prod.gold.dim_neighbourhood
      EXCEPT ALL SELECT * FROM trippilot_test.reference.dim_neighbourhood)),
    (SELECT count(*) FROM (SELECT * FROM trippilot_test.reference.dim_neighbourhood
      EXCEPT ALL SELECT * FROM trippilot_prod.gold.dim_neighbourhood))
  UNION ALL
  SELECT 'agg_neighbourhood_profile',
    (SELECT count(*) FROM (SELECT * FROM trippilot_prod.gold.agg_neighbourhood_profile
      EXCEPT ALL SELECT * FROM trippilot_test.reference.agg_neighbourhood_profile)),
    (SELECT count(*) FROM (SELECT * FROM trippilot_test.reference.agg_neighbourhood_profile
      EXCEPT ALL SELECT * FROM trippilot_prod.gold.agg_neighbourhood_profile))
  UNION ALL
  SELECT 'agg_city_profile',
    (SELECT count(*) FROM (SELECT * FROM trippilot_prod.gold.agg_city_profile
      EXCEPT ALL SELECT * FROM trippilot_test.reference.agg_city_profile)),
    (SELECT count(*) FROM (SELECT * FROM trippilot_test.reference.agg_city_profile
      EXCEPT ALL SELECT * FROM trippilot_prod.gold.agg_city_profile))
)
SELECT * FROM differences;
