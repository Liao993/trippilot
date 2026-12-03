# TripPilot dbt project (F10.1 spike)

Proves dbt Core runs on this Databricks Free Edition workspace against
the test catalog: one source, one staging view (`stg_silver__listings`)
and two built-in tests (`unique`, `not_null` on `listing_snapshot_key`).
No Gold business models yet - those are F10.3 (F10.2 adds the neighbourhood reference and geometry Silver first).

## Layout

- `dbt_project.yml` - project named `trippilot`; staging models are views.
- `profiles.yml` - two targets: `test` -> catalog `trippilot_test`, `dev` ->
  catalog `trippilot_dev`; both write to schema `gold` and connect to the
  workspace's single SQL warehouse (Serverless Starter Warehouse). The
  token is never stored - it comes from the `DBT_ACCESS_TOKEN` env var
  Databricks injects for the job's run-as principal.
- `models/staging/sources.yml` - source `silver.airbnb_listings_silver_validated`
  in the active target's catalog (`{{ target.catalog }}`, never hard-coded).
- `models/staging/stg_silver__listings.sql` - the staging view (key columns +
  analysis fields + `listing_snapshot_key`; no personal host fields).
- `models/staging/stg_silver__listings.yml` - built-in tests on the key.
- `tests/` - reserved for singular tests (empty in this spike).

## How to run

The spike runs through the Databricks job **"F10.1 dbt build (test)"**
(job id 407190079291523): a single dbt task on serverless compute with
commands `dbt deps` and `dbt build --target test`. The task's source is
this Git folder's working tree (`dbt/` project), and `profiles.yml` sits
in the project root, which is the dbt task's default profiles directory
when no SQL warehouse is selected on the task. Run it from the Jobs UI
(Run now) or the Jobs API; each run writes only to the test target.

Before the first build, reserve the gold schema in the test catalog by
running `notebooks/ops/setup_control_tables.py` in test mode
(idempotent CREATE SCHEMA IF NOT EXISTS; also used for the dev catalog
after approval).

To run dbt locally from `dbt/`, supply a token in `DBT_ACCESS_TOKEN`
(e.g. `DBT_ACCESS_TOKEN=... dbt build --target test`); `dbt parse`
works offline with any placeholder value.

## Pinned versions

- dbt-databricks: **1.13.1** (pinned in the job's serverless environment;
  also verified locally)
- dbt Core: **1.12.7** (installed as the pinned adapter's dependency)

## Run option used

The Databricks job with a **dbt task** (option 6a) worked on this Free
Edition workspace - no notebook fallback was needed. Serverless dbt CLI
environment with `dbt-databricks==1.13.1`, source = this Git folder,
models built on the workspace's single SQL warehouse (Serverless Starter
Warehouse) through the checked-in `profiles.yml` (token injected at run
time via the `DBT_ACCESS_TOKEN` env var; nothing stored in the repo).

## Evidence (2026-12-03, trippilot_test only)

- Run 1 (run id 787406097207231): `dbt deps` + `dbt build --target test` ->
  "Completed successfully", PASS=3 WARN=0 ERROR=0 - view
  `gold.stg_silver__listings` created, `not_null` and `unique` on
  `listing_snapshot_key` both PASS.
- `trippilot_test.gold.stg_silver__listings`: **22,050 rows,
  22,050 distinct listing_snapshot_key**.
- Run 2 (run id 145856696190691, idempotency rerun): identical result -
  PASS=3 WARN=0 ERROR=0, and the view again returns 22,050 rows /
  22,050 distinct keys.
- `trippilot_dev` untouched (no writes; the dev target exists in
  `profiles.yml` but was never selected).
