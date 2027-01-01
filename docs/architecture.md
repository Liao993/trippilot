# Architecture

What is on the `main` branch today. Future work is in the [project plan](project-plan.md).

TripPilot turns Inside Airbnb files into tested tables that a travel assistant can use. Sixty cities are switched on, with September 2026 snapshots or the closest date: Toronto, Vancouver, Montreal, Ottawa, Quebec City, New York City, Boston, Chicago, San Francisco, Los Angeles, San Diego, Seattle, Washington DC, New Orleans, Las Vegas, London, Greater Manchester, Edinburgh, Dublin, Paris, Amsterdam, Berlin, Barcelona, Rome, Lisbon, Tokyo, Hong Kong, Singapore, Sydney, Melbourne, Victoria, Winnipeg, Portland, Nashville, Denver, Hawaii, Broward County (Fort Lauderdale), Dallas, Bristol, Brisbane, Tasmania, Brussels, Cape Town, Copenhagen, Stockholm, Vienna, Prague, Budapest, Porto, Madrid, Florence, Venice, Athens, Rotterdam, Taipei, Bangkok, Rio de Janeiro, Buenos Aires, Mexico City and Nairobi. The assistant itself is not built yet.

## Data flow

```text
Inside Airbnb files, downloaded by hand, checked and zipped on the owner's Mac
        |
        v
RAW       unchanged files, one folder per city and date   ADR-014
        |   loads recorded in bronze.load_log             ADR-013
        v
BRONZE    3 tables, raw strings, source details           ADR-004
        |   PySpark, one city and snapshot at a time      ADR-005
        v
SILVER    typed and checked, rejected rows kept           ADR-010
        |   PySpark, rules in YAML contracts              ADR-009
        v
STAGING   dbt views, no personal host details
        |
        v
GOLD      1 fact, 1 dimension, 2 summaries                ADR-011
            dbt, run as a task of the job                 ADR-002
```

## Layers

| Layer | What is built | Where the code is |
| --- | --- | --- |
| Raw files | Published files, unchanged, in `raw/airbnb/<city>/<date>/` | a volume in the `raw` schema |
| New city files | Links from a saved page, checks, one zip that the job unpacks | `src/airbnb/city_files.py` |
| Bronze | Listings, neighbourhood list, neighbourhood shapes | `src/airbnb/loader.py` |
| Stops | Stations, tram stops and airports from OpenStreetMap, for cities with `stops: true`; raw files in the `transit` volume. See [ADR-018](decisions/ADR-018-stops-from-openstreetmap.md) | `src/transport/` |
| Silver | Listings (typed, then accepted or rejected), neighbourhoods with area, listing location check | `src/airbnb/listings_silver.py`, `listings_validation.py`, `neighbourhoods_silver.py` |
| Gold | `fct_listing_snapshot` (with prices in CAD, nine amenities and straight-line distances to the nearest stop, main station and main airport), `dim_neighbourhood`, `dim_city`, `dim_airport`, `agg_neighbourhood_profile`, `agg_city_profile`, `agg_city_quality`, and the metric view `listing_metrics`: one definition of each number | `dbt/models/` |
| Monitoring | One dashboard on `agg_city_quality`: a row per city and date | `dashboards/` |
| Tracking | One load log: file, hash, status, row count, time | `bronze.load_log`, `src/airbnb/loader.py` |

Reviews, the calendar and the two summary files are not loaded, because nothing used them.

## Environments

| Catalog | Holds |
| --- | --- |
| `trippilot_dev` | The sandbox, with samples of the cities. The `dev` target of `databricks.yml` and `just dbt` write to it |
| `trippilot_prod` | The official data |

One job (`databricks.yml`) runs load and Silver for each city with new files, then dbt once, then a final check. Gold reads only cities that finished Silver. See [ADR-016](decisions/ADR-016-one-run-ready-cities.md). A merge to `main` releases it to `trippilot_prod` after the owner approves ([runbook](runbook-release.md)). The catalog is a job setting. See [ADR-015](decisions/ADR-015-dev-and-prod-catalogs.md).

## Checks

- **Every pull request:** ruff, pytest, contract checks, dependency and secret scans, and `dbt parse`.
- **In Databricks only:** a few map functions, and the dbt tests on real tables. CI skips them. The dbt tests run in every release.

To run the checks yourself you need Python 3.11, Java 21 and [just](https://github.com/casey/just): `just setup` once, then `just check`. Loading data also needs your own Databricks workspace ([runbook](runbook-release.md)).

## Decisions

| Record | Decision |
| --- | --- |
| [ADR-001](decisions/ADR-001-databricks-free-edition.md) | Run everything on Databricks Free Edition |
| [ADR-002](decisions/ADR-002-pyspark-silver-dbt-gold.md) | Use PySpark up to Silver and dbt for Gold |
| [ADR-003](decisions/ADR-003-immutable-source-files.md) | Keep every source file unchanged and identify it by its content |
| [ADR-004](decisions/ADR-004-source-faithful-bronze.md) | Keep Bronze as raw strings, with one table per source file |
| [ADR-005](decisions/ADR-005-replace-one-city-snapshot.md) | Rewrite one city and snapshot at a time |
| [ADR-006](decisions/ADR-006-separate-test-catalog.md) | Separate test and development data by catalog |
| [ADR-007](decisions/ADR-007-three-tracking-tables.md) | Track files, availability and loads in three tables |
| [ADR-008](decisions/ADR-008-city-registry.md) | Control which cities run from one registry |
| [ADR-009](decisions/ADR-009-yaml-contracts.md) | Describe tables and quality rules in YAML contracts |
| [ADR-010](decisions/ADR-010-no-silent-row-loss.md) | Accept or reject every Silver row with a reason |
| [ADR-011](decisions/ADR-011-gold-model-design.md) | Build Gold from one fact, one dimension and two summaries |
| [ADR-012](decisions/ADR-012-robot-account-and-local-runs.md) | Coding agents use a sandbox robot account through the Databricks CLI |
| [ADR-013](decisions/ADR-013-one-load-log.md) | Remember loads in one load log (replaces ADR-007) |
| [ADR-014](decisions/ADR-014-raw-schema-paths.md) | Store files in the `raw` schema, one folder per city and date (updates ADR-003) |
| [ADR-015](decisions/ADR-015-dev-and-prod-catalogs.md) | Separate dev and prod by catalog and account (replaces ADR-006) |
| [ADR-016](decisions/ADR-016-one-run-ready-cities.md) | One job run for all cities, and Gold reads only ready cities |
| [ADR-017](decisions/ADR-017-neighbourhood-is-group-and-name.md) | A neighbourhood is its group and name |
| [ADR-018](decisions/ADR-018-stops-from-openstreetmap.md) | Stops come from OpenStreetMap |
| [ADR-019](decisions/ADR-019-names-without-area-or-listings.md) | A listed name needs an area or a listing |
| [ADR-020](decisions/ADR-020-comparable-prices.md) | Compare prices in CAD at one fixed rate, for short stays only |
| [ADR-021](decisions/ADR-021-metric-view.md) | Define each number once, in a Unity Catalog metric view |

These records were written on 2026-12-22 from the pull requests, code comments and feature briefs of F02 to F10. Where no reason was recorded, the record says so. New ones start from the [template](decisions/ADR-000-template.md).
