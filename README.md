# TripPilot: a production data platform on Databricks

[![CI](https://github.com/Liao993/trippilot/actions/workflows/lint-test.yml/badge.svg)](https://github.com/Liao993/trippilot/actions/workflows/lint-test.yml)
![Databricks](https://img.shields.io/badge/Databricks-FF3621?logo=databricks&logoColor=white)
![PySpark](https://img.shields.io/badge/PySpark-E25A1C?logo=apachespark&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)
![Delta Lake](https://img.shields.io/badge/Delta_Lake-00ADD4)
![Unity Catalog](https://img.shields.io/badge/Unity_Catalog-1B3139)
![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-2088FF?logo=githubactions&logoColor=white)

<img src="docs/images/trippilot.svg" alt="One million rental listings from 60 cities in one tested Databricks lakehouse. 1,022,865 listings in production, 0 rows lost from Bronze to Gold, more than 400 automated tests, 0 dollars running cost. Next: an AI assistant." width="100%">

**Where should you stay in a new city?** TripPilot turns rental listings and train stations from 60 cities into numbers you can compare: price, location and choice, for every neighbourhood.

## Skills this project shows

| Skill | What I built | See it |
| :--- | :--- | :--- |
| **Databricks** | One job with three tasks on serverless compute, deployed from code. Separate development and production catalogs in Unity Catalog | [Job](databricks.yml), [release](.github/workflows/release.yml) |
| **Data engineering** | PySpark pipeline that skips files already loaded, keeps every rejected row with its reason, and keeps going when one city fails | [Pipeline](src/pipeline.py), [data contracts](contracts/airbnb/silver_listings_validation.yml) |
| **Analytics engineering** | dbt star schema, tests on real data, and a metric layer where each of 12 numbers has one definition | [Models](dbt/models/gold), [metrics](dbt/models/gold/listing_metrics.sql), [tests](dbt/tests) |
| **AI engineering** | *Next:* an assistant that answers from these numbers and cites its sources | |

Proof from production: the [full release of 60 cities](https://github.com/Liao993/trippilot/actions/runs/51836148347) took 28 minutes and counted the same 1,022,865 listings in Bronze and in Gold.

## Questions it answers

- What does a night cost in each neighbourhood, in Canadian dollars or the local currency?
- Which areas are within 500 m of a train, subway or tram stop?
- How much does a monthly stay cost per night?
- Can I trust the number, or does it rest on too few listings?

Nobody has to write a formula. This query lists the areas of Lisbon by price:

```sql
SELECT neighbourhood,
       MEASURE(median_price_cad) AS price_per_night,
       MEASURE(near_stop_share)  AS close_to_a_train,
       MEASURE(listing_count)    AS listings
FROM gold.listing_metrics
WHERE city_name = 'Lisbon'
GROUP BY neighbourhood
ORDER BY price_per_night;
```

## How it works

```mermaid
flowchart LR
    A[Rental listings<br>Inside Airbnb] --> B[Bronze<br>as received]
    O[Stations, airports<br>OpenStreetMap] --> B
    B -->|PySpark| S[Silver<br>typed and checked]
    S -->|dbt| G[Gold<br>star schema]
    G --> M[Metric layer]
    G --> D[Quality<br>dashboard]
    M -.-> N[Next:<br>AI assistant]
```

Every change is tested before it is merged. Nothing reaches production until I approve the release.

## Problems I solved

- **The same number everywhere.** A price computed in two places can drift apart. Each metric now has one definition, and a test compares it with the Gold tables in every release. [Decision](docs/decisions/ADR-021-metric-view.md)
- **Prices you can compare.** Cities publish prices in 19 currencies, and some are for a whole month. I convert them at one fixed rate and keep monthly stays apart. [Decision](docs/decisions/ADR-020-comparable-prices.md)
- **The missing main station.** The map data showed no main station for Toronto, because it was stored under another name. A missing station now fails that city's load instead of giving a wrong distance. [Decision](docs/decisions/ADR-018-stops-from-openstreetmap.md)

## Look deeper

[Architecture](docs/architecture.md) · [21 decision records](docs/decisions) · [Project plan](docs/project-plan.md)

---

Prices are a snapshot from September 2026, and distances are straight lines. Listings: [Inside Airbnb](https://insideairbnb.com). Stations and airports: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, ODbL. This is a personal, non-commercial project.
