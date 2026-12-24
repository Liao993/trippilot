# TripPilot dbt project (F10)

Builds TripPilot's Gold layer from validated Silver with dbt Core:
staging views over the Silver products, then the four Gold models,
each under built-in and singular tests. No dbt packages are used.

## Layers (staging -> gold)

- **Staging** (`models/staging/`, materialized as views, schema
  `staging` in the target's catalog): projections of the validated
  Silver products (listings, neighbourhood reference, listing
  location check) with no personal host fields. F10.4 gives staging
  its own schema - `trippilot_test.staging` / `trippilot_dev.staging` -
  so the `gold` schema holds only Gold tables. The
  `generate_schema_name` macro in `macros/` keeps the schema exactly
  `staging` (dbt's default would produce `gold_staging`).
- **Gold** (`models/gold/`, materialized as tables, schema `gold` in
  the target's catalog): `dim_neighbourhood` (official neighbourhood
  list), `fct_listing_snapshot` (one row per validated listing per
  snapshot), `agg_neighbourhood_profile` and `agg_city_profile`
  (supply and price profiles per grain).
- `models/staging/sources.yml` resolves the Silver tables in the
  active target's catalog (`{{ target.catalog }}`, never hard-coded),
  so the same project builds into test or dev.
- `tests/` holds the singular tests (reconciliation, share bounds,
  area positivity, price nullability, composite-key uniqueness).

## How to run

From the repo root:

```bash
just dbt run --select dim_neighbourhood   # test target (trippilot_test)
just dbt build                            # models and tests
```

`just dbt` reads the `trippilot-dev` profile in `~/.databrickscfg` (set
`DATABRICKS_CONFIG_PROFILE` to use another) and uses the workspace's only SQL
warehouse. No address, ID or secret is stored in the repo. Set `DBT_SCHEMA`
to build Gold models somewhere other than `gold`.

Targets (in `profiles.yml`): `test` -> catalog `trippilot_test`, `dev` ->
catalog `trippilot_dev`. The robot account has no access to `trippilot_dev`.

Before the first build in a catalog, reserve its schemas by running
`notebooks/ops/setup_control_tables.py` in that mode (idempotent
CREATE SCHEMA IF NOT EXISTS for `silver`, `gold` and, since F10.4,
`staging`; also used for the dev catalog after approval).

## Where the descriptions appear

Every Gold model carries business descriptions (grain, purpose, units,
caveats) at the table and column level in its `.yml` contract. Since
F10.4, `persist_docs` (relation + columns) is enabled for the gold
layer in `dbt_project.yml`, so those descriptions are written to
Unity Catalog as table and column comments - visible with
`DESCRIBE TABLE EXTENDED` and available to any tool that queries
Gold. The descriptions state the project's truthfulness rules:
prices are observed nightly listed amounts in the city's currency
(Toronto: CAD) at the snapshot date with no FX conversion; listings
without a published price keep `price` null and are excluded from
price measures, never filled; `location_status` is a geometry
warning, not a correction of the stated neighbourhood.

## CI check

CI runs `just check`, which includes `dbt parse --target test` with dummy
values. It never connects to the workspace.

## Pinned versions

- dbt-databricks: **1.13.1** (pinned in `requirements-dbt.txt`)
- dbt Core: **1.12.7** (installed as the pinned adapter's dependency)

## Evidence

- **F10.1 (2026-12-03, spike)**: first build through a Databricks job - PASS=3 WARN=0 ERROR=0, staging view with
  22,050 rows / 22,050 distinct keys; idempotent rerun identical.
- **F10.3 (2026-12-03, Gold models with tests)**: build through the
  same job - 42/42 PASS (4 gold tables, 3 staging views, 35 tests),
  WARN=0 ERROR=0; row counts fct 22,050 / dim 140 / neighbourhood
  profile 140 / city profile 1; idempotent second run with identical
  xxhash64 checksums.
- **F10.4 (2026-12-03, docs & CI)**: dbt build through the same job -
  each
  42/42 PASS WARN=0 ERROR=0; every Gold table shows its table comment
  and every column its comment (29/29, 5/5, 17/17, 12/12 columns;
  DESCRIBE TABLE EXTENDED); staging views moved to
  `trippilot_test.staging` and `gold` holds only the four Gold tables;
  identical row counts and xxhash64 checksums across reruns.
