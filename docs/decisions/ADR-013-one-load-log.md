# ADR-013: Remember loads in one load log

Status: Accepted, 2026-12-23. Replaces [ADR-007](ADR-007-three-tracking-tables.md).
Feature: [F12 Pre-plan](https://app.notion.com/p/43f2e244540480dfb403e844e8b0a975)

## Context
Three tracking modules held more than 1,700 lines. The loader only needs to know whether a file is already loaded, and whether it changed.

## Decision
One table per catalog, `bronze.load_log`, with one row per city, snapshot and dataset: file name, SHA-256 hash, status, row count, invalid row count, run ID, time and error.

- Same hash and the Bronze table still holds the rows: skip.
- Different hash for a loaded city and date: refuse.
- Failed or missing: load.

## Alternatives
- **Keep the three tables.** Rejected: the availability table had no writer, and the other two answered the same question in two places.
- **No log, compare with Bronze only.** Rejected: a changed file would replace loaded rows without notice.

## Consequences
The log keeps the latest result per file, not every run. The job run history in Databricks covers that.
