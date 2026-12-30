# ADR-021: One definition per number, in a Unity Catalog metric view

Status: Accepted, 2026-12-30
Feature: https://app.notion.com/p/4412e2445404805aa075e7a94f5f50ad

## Context
Each number was written inside a dbt model. An AI model asked for "the usual
price in London" would have to write its own SQL and could invent the formula.

## Decision
- `gold.listing_metrics`, a metric view built by dbt over
  `fct_listing_snapshot`, holds 12 metrics and the filters, each with a
  description and synonyms.
- A model only chooses a metric, filters and a grouping; our code writes the SQL.
- It reads the newest data date of each city (`dim_city.latest_snapshot_date`),
  so a second quarter never counts a listing twice.
- Long stays have their own price (`monthly_median_price_cad`), never mixed with
  the short-stay one (ADR-020).
- `dbt/tests/gold_metrics_match.sql` compares it with the Gold tables in every
  release.

## Alternatives
- Plain dbt tables: every combination of filters needs its own table or new SQL.
- Creating the view with SQL in the job: works, but outside dbt's order and tests.

## Consequences
Queries use `measure()`. The city and neighbourhood tables still hold their own
copies of a few formulas; the test catches a difference. Comparing quarters
needs a second view or a change here.
