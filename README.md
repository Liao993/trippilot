# TripPilot: a production data platform on Databricks

[![CI](https://github.com/Liao993/trippilot/actions/workflows/lint-test.yml/badge.svg)](https://github.com/Liao993/trippilot/actions/workflows/lint-test.yml)
![Databricks](https://img.shields.io/badge/Databricks-FF3621?logo=databricks&logoColor=white)
![PySpark](https://img.shields.io/badge/PySpark-E25A1C?logo=apachespark&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)
![Delta Lake](https://img.shields.io/badge/Delta_Lake-00ADD4)
![Unity Catalog](https://img.shields.io/badge/Unity_Catalog-1B3139)
![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-2088FF?logo=githubactions&logoColor=white)

<img src="docs/images/trippilot.svg" alt="One million rental listings from 60 cities in one tested Databricks lakehouse. 1,022,865 listings in production, 0 rows lost from Bronze to Gold, more than 400 automated tests, 0 dollars running cost. Next: an AI assistant." width="100%">

**Where should you stay in a new city?** TripPilot makes 60 cities comparable by price, location and choice.

## What the data shows

<img src="docs/images/price-and-train.svg" alt="Chart of 60 cities: price per night against the share of rentals near a train. Porto, Prague, Tokyo, Athens, Budapest, Hong Kong and Taipei cost under 200 Canadian dollars a night, with at least 70 percent of rentals near a stop." width="100%">

<details>
<summary>The query behind this chart: no formulas, only named metrics</summary>

```sql
SELECT city_name,
       MEASURE(median_price_cad)       AS price_cad,
       MEASURE(near_stop_share)        AS near_train,
       MEASURE(short_stay_price_share) AS price_share
FROM gold.listing_metrics
GROUP BY city_name;
```

</details>

## What I built

<img src="docs/images/skills.svg" alt="Databricks: Unity Catalog, dev and prod apart, serverless jobs as code. Data engineering: PySpark pipeline, safe to run again, no row lost in silence. Analytics engineering: dbt star schema, 12 metrics defined once, tested on real data." width="100%">

**See the code:** [Databricks job](databricks.yml) · [PySpark pipeline](src/pipeline.py) · [data contracts](contracts/airbnb/silver_listings_validation.yml) · [dbt models](dbt/models/gold) · [metric layer](dbt/models/gold/listing_metrics.sql) · [data tests](dbt/tests)

**Next:** AI engineering, with an assistant that answers from these numbers.

## How the data is modelled

<img src="docs/images/lineage.svg" alt="Data lineage. Inside Airbnb files, OpenStreetMap stations and settings go through Bronze (as published), Silver (typed and checked) into Gold, built with dbt: staging views first, then marts with a star schema: fct_listing_snapshot with dim_neighbourhood, dim_airport and dim_city. Summary tables and the metric layer, 12 metrics defined once, read from it. Next: an app and an AI assistant." width="100%">

## How a change reaches production

```mermaid
flowchart LR
    A[Pull request] --> B[Automatic<br>tests]
    B --> C[Merge]
    C --> D{I approve<br>the release}
    D --> E[Deploy and<br>load new files]
    E --> F[Count check:<br>no row lost]
```

[See a real release](https://github.com/Liao993/trippilot/actions/runs/51836148347): 60 cities in 28 minutes.

## Problems I solved

- **Prices in 19 currencies**, some for a whole month: [made comparable](docs/decisions/ADR-020-comparable-prices.md).
- **The same number computed in two places:** [one definition each, tested in every release](docs/decisions/ADR-021-metric-view.md).
- **Toronto without a main station:** [a missing station now stops the load](docs/decisions/ADR-018-stops-from-openstreetmap.md).

[Architecture](docs/architecture.md) · [Decision records](docs/decisions) · [Project plan](docs/project-plan.md)

---

Listings: [Inside Airbnb](https://insideairbnb.com). Stations: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, ODbL. Distances are straight lines. Personal, non-commercial project.
