# ADR-002: Use PySpark up to Silver and dbt for Gold

Status: Accepted, 2026-12-03 (recorded 2026-12-22). The run path (a Databricks job) is replaced by [ADR-012](ADR-012-robot-account-and-local-runs.md).
Feature: F09 Listings Silver (PR [#38](https://github.com/Liao993/trippilot/pull/38)) and F10 Gold products (PRs [#45](https://github.com/Liao993/trippilot/pull/45), [#48](https://github.com/Liao993/trippilot/pull/48))

## Context
The Medallion layers do two kinds of work. Bronze and Silver read files, parse types and check rows. Gold joins and aggregates clean tables to answer business questions.

## Decision
- PySpark owns source to Silver. dbt owns Gold. One model is never split between the two.
- Gold reads only Silver, through dbt staging views.
- dbt runs as a dbt task in a Databricks job. A small spike (F10.1) proved this works on Free Edition before any Gold table was built.

## Alternatives
- **Read Bronze directly from Gold.** Rejected so that Gold uses only validated data.
- **Run dbt from a notebook.** Kept only as the fallback if the job task had not worked on Free Edition.
- **Run dbt with a personal access token.** Not needed. Databricks gives the job a credential at run time, so no token is stored.

## Consequences
- There are two tools and two test styles: pytest for PySpark, dbt tests for Gold.
- dbt gives Gold its model dependencies, tests and column descriptions, which are also saved in Unity Catalog.
- The dbt version is pinned (`dbt-databricks` 1.13.1). CI only runs `dbt parse`, so model results are tested in Databricks, not in CI.
- The dbt profile expects the token that a Databricks job provides. Running dbt from a laptop needs its own login.
