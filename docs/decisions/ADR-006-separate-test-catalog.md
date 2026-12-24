# ADR-006: Separate test and development data by catalog

Status: Accepted, 2026-11-23 (recorded 2026-12-22). A new dev and prod design is being proposed and would supersede this record.. Since F12 step 9 the job passes the catalog name and the run mode is gone
Feature: F07.4 Test isolation (PR [#35](https://github.com/Liao993/trippilot/pull/35)), replacing the table suffixes from F02.2 (PR [#11](https://github.com/Liao993/trippilot/pull/11))

## Context
Test runs first wrote to tables ending in `_test` inside `trippilot_dev`, next to the official data. One wrong name could overwrite it.

## Decision
- `trippilot_test` holds test data and `trippilot_dev` holds the official data. Schema and table names are the same in both.
- `src/common/environment.py` is the only place that turns a table's short name into a full one. It refuses a table in the wrong catalog.
- Notebooks and dbt start in test unless someone chooses otherwise.
- dbt follows the same rule with its `test` and `dev` targets.

## Alternatives
- **Keep the `_test` suffixes.** Replaced because test and official data shared one catalog, and names had to be right everywhere.
- **Copy the development data into the test catalog.** Rejected. The test catalog was filled by running the pipeline, which also exposed a real bug in the reload history.

## Consequences
- A test run cannot write to the official tables through the resolver.
- Code, not permissions, enforces the split. Code that skips the resolver is not stopped.
- The test catalog holds the full Toronto data, so a full test repeats the full load.
- The names mislead: the code calls `trippilot_dev` "live", and there is no real production catalog.
- The landed source files live in a volume inside `trippilot_dev`, so dropping that catalog would delete them.
