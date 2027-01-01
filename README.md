<img src="docs/images/trippilot.svg" alt="Rental listings and train stations from 60 cities go through raw, clean and ready layers to show how close each rental is to a train. An AI travel assistant comes next" width="100%">

# TripPilot

**Where should you stay in a new city?** TripPilot brings rental listings and train stations from 60 cities into one tested data model on Databricks. An AI assistant that answers from those numbers and shows its sources comes next.

**Status (January 2027):** the data platform and its metric layer are in production. The app and the AI assistant are not built yet.

| In production | |
| :--- | ---: |
| Cities | 60 |
| Rental listings | 1,022,865 |
| Neighbourhoods | 3,682 |
| Train, subway and tram stops | 16,964 |
| Currencies | 19 |
| Running cost | USD 0 (Databricks Free Edition) |

Counts are from the [release of 2026-12-25](https://github.com/Liao993/trippilot/actions/runs/51836148347), which checked all 60 cities from Bronze to Gold in 28 minutes.

## What it can answer today

- **Prices:** what does a night cost in each city or neighbourhood, in Canadian dollars or the local currency?
- **Location:** how far is a rental from the nearest train or tram, the main station and the airport?
- **Choice:** which areas have the most rentals, and how many are entire homes?
- **Trust:** how many listings have no price, or a position outside their stated neighbourhood?

## How it works

```mermaid
flowchart LR
    A[Inside Airbnb<br>listings, neighbourhoods] --> R[Raw files<br>never changed]
    O[OpenStreetMap<br>stops, airports] --> R
    R --> B[Bronze<br>as received]
    B --> S[Silver<br>typed and checked]
    S --> G[Gold<br>facts and summaries]
    G --> D[Quality dashboard]
    G --> M[Metric layer<br>one definition per number]
    M -.-> N[Next: app,<br>AI assistant]
```

1. **Collect.** A script downloads stations and airports from the OpenStreetMap API. Rental files are downloaded by hand, checked and zipped. Every source file is kept unchanged.
2. **Load (Bronze, PySpark).** Rows are stored as received. A load log records each file, so an unchanged file is skipped.
3. **Clean (Silver, PySpark).** Rules written in YAML contracts accept or reject each row. A rejected row is kept with its reason, never dropped in silence.
4. **Model (Gold, dbt).** One fact table, dimensions for neighbourhoods, cities and airports, and three summary tables: by neighbourhood, by city and by data quality.
5. **Define (metric view).** Twelve metrics, such as the median price, each have one formula. The app and the assistant will pick a metric and filters, and never write their own formula.
6. **Check.** Row counts are compared from Bronze to Gold. The run fails if a city lost or doubled rows.

One Databricks job runs all of this. A city that fails does not stop the others.

## Tools

| Job | Tool |
| :--- | :--- |
| Platform and storage | Databricks, Delta Lake, Unity Catalog |
| Loading and cleaning | Python, PySpark |
| Modeling | dbt, SQL |
| Metrics | Unity Catalog metric view, built by dbt |
| Data quality | YAML data contracts, dbt tests, pytest |
| Deployment | Declarative Automation Bundles, GitHub Actions |
| Monitoring | Databricks dashboard |

## Problems worth reading about

- **The main station that was missing.** The first release with map data found no main station for Toronto: on the map, only a streetcar stop is called exactly "Union Station". Station names are now checked against the real files, and a missing station fails that city's load. [ADR-018](docs/decisions/ADR-018-stops-from-openstreetmap.md)
- **Missing prices.** Some listings have no price. They are kept with a warning and left out of price figures, so no price is ever made up. [ADR-010](docs/decisions/ADR-010-no-silent-row-loss.md)
- **Two neighbourhoods, one name.** Lisbon lists "Ventosa" twice, in two different municipalities, so a neighbourhood is identified by its group and its name. [ADR-017](docs/decisions/ADR-017-neighbourhood-is-group-and-name.md)
- **Safe releases.** Development and production are separate catalogs. A merge shows what would change, then waits for my approval before it touches production. [ADR-015](docs/decisions/ADR-015-dev-and-prod-catalogs.md)

Every important choice has a short record in [docs/decisions](docs/decisions/).

## What comes next

| Step | Status |
| :--- | :--- |
| Data platform for 60 cities, with transport distances | Live |
| Metrics defined once, for the app and the assistant | Live |
| Test how well an AI model picks the right metric | Next |
| First app, numbers only | Planned |
| Travel guides, search and an AI assistant that cites its sources | Planned |

All features, with their pull requests, are in the [project plan](docs/project-plan.md).

**Known limits:** distances are straight lines, not walking routes. Prices are a snapshot from September 2026, not live. Prices in Canadian dollars use one fixed exchange rate, so they are good for comparing cities, not for paying.

## Run the checks

You need Python 3.11, Java 21 and [just](https://github.com/casey/just).

```bash
just setup   # create the environment
just check   # style, contracts, tests with local Spark, dbt parse
```

Loading data also needs your own Databricks workspace. See the [release runbook](docs/runbook-release.md).

| Folder | What it holds |
| :--- | :--- |
| `src/` | Loading, cleaning and checks (PySpark) |
| `dbt/` | Gold models and their tests |
| `contracts/` | Columns and quality rules of each table |
| `config/` | The city list and settings |
| `docs/` | [Architecture](docs/architecture.md), [project plan](docs/project-plan.md), [decisions](docs/decisions/), [release runbook](docs/runbook-release.md) |

## Data credits

Listings and neighbourhoods: [Inside Airbnb](https://insideairbnb.com). Stations, tram
stops and airports: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, under the
Open Database Licence (ODbL). The data itself is not stored in this repo.

This is a personal, non-commercial learning project. It is not a booking service.
