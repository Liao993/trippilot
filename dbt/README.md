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

The proven run path is the Databricks job **"F10.1 dbt build (test)"**
(job id 407190079291523): a single dbt task on serverless compute with
commands `dbt deps` and `dbt build --target test`. The task's source is
this Git folder's working tree, and `profiles.yml` sits in the project
root (the dbt task's default profiles directory when no SQL warehouse
is selected on the task). Run it from the Jobs UI (Run now) or the Jobs
API; each run writes only to the selected target.

Targets (in `profiles.yml`): `test` -> catalog `trippilot_test`, `dev` ->
catalog `trippilot_dev`; both connect to the workspace's single SQL
warehouse (Serverless Starter Warehouse). The token is never stored -
it comes from the `DBT_ACCESS_TOKEN` env var Databricks injects for the
job's run-as principal.

Before the first build in a catalog, reserve its schemas by running
`notebooks/ops/setup_control_tables.py` in that mode (idempotent
CREATE SCHEMA IF NOT EXISTS for `silver`, `gold` and, since F10.4,
`staging`; also used for the dev catalog after approval).

To run dbt locally from `dbt/`, supply a token in `DBT_ACCESS_TOKEN`
(e.g. `DBT_ACCESS_TOKEN=... dbt build --target test`); `dbt parse`
works offline with any placeholder value.

## Where the descriptions appear

Every Gold model carries business descriptions (grain, purpose, units,
caveats) at the table and column level in its `.yml` contract. Since
F10.4, `persist_docs` (relation + columns) is enabled for the gold
layer in `dbt_project.yml`, so those descriptions are written to
Unity Catalog as table and column comments - visible with
`DESCRIBE TABLE EXTENDED` and read by Genie when it answers questions
over Gold. The descriptions state the project's truthfulness rules:
prices are observed nightly listed amounts in the city's currency
(Toronto: CAD) at the snapshot date with no FX conversion; listings
without a published price keep `price` null and are excluded from
price measures, never filled; `location_status` is a geometry
warning, not a correction of the stated neighbourhood.

## CI check

`.github/workflows/lint-test.yml` has a dedicated `dbt-parse` job
(F10.4): it installs the pinned adapter from `requirements-dbt.txt`
(dbt-databricks 1.13.1; separate file so the main job's pip-audit scope
is unchanged) and runs `dbt parse --target test` with a dummy
`DBT_ACCESS_TOKEN`. It never connects to the workspace - `dbt parse`
only compiles profiles, models, macros and tests - and it must pass on
every PR.

## Pinned versions

- dbt-databricks: **1.13.1** (pinned in the job's serverless
  environment, in `requirements-dbt.txt` for CI, and verified locally)
- dbt Core: **1.12.7** (installed as the pinned adapter's dependency)

## Evidence

- **F10.1 (2026-12-03, spike)**: first build through job 407190079291523
  (run 787406097207231) - PASS=3 WARN=0 ERROR=0, staging view with
  22,050 rows / 22,050 distinct keys; idempotent rerun (run
  145856696190691) identical.
- **F10.3 (2026-12-03, Gold models with tests)**: build through the
  same job - 42/42 PASS (4 gold tables, 3 staging views, 35 tests),
  WARN=0 ERROR=0; row counts fct 22,050 / dim 140 / neighbourhood
  profile 140 / city profile 1; idempotent second run with identical
  xxhash64 checksums.
- **F10.4 (2026-12-03, docs & CI)**: dbt build through the same job
  (runs 915304860657753, 909379726844230, 97435926829919) - each
  42/42 PASS WARN=0 ERROR=0; every Gold table shows its table comment
  and every column its comment (29/29, 5/5, 17/17, 12/12 columns;
  DESCRIBE TABLE EXTENDED); staging views moved to
  `trippilot_test.staging` and `gold` holds only the four Gold tables;
  identical row counts and xxhash64 checksums across reruns.
