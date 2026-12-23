# ADR-004: Keep Bronze as raw strings, with one table per source file

Status: Accepted, 2026-11-17 (recorded 2026-12-22)
Feature: F05 to F07 Bronze (PRs [#20](https://github.com/Liao993/trippilot/pull/20), [#25](https://github.com/Liao993/trippilot/pull/25), [#29](https://github.com/Liao993/trippilot/pull/29), [#33](https://github.com/Liao993/trippilot/pull/33))

## Context
Inside Airbnb publishes seven files for each city. They have different columns and row meanings, and two of them are thin copies of the detailed files.

## Decision
- Each file gets its own Bronze table.
- Every source value stays a string. Dates and prices are converted in Silver.
- A row that fails a basic check stays in Bronze with a status and a reason.
- One shared flow in `src/airbnb/bronze_flow.py` holds the loading steps. Six of the seven notebooks only pass settings to it.

## Alternatives
- **One combined table.** Rejected because it mixes different columns and row meanings.
- **Let Spark guess the types.** Rejected because a wrong guess can silently change or lose a source value.
- **A separate table for bad rows.** Considered in F06.2. Keeping them in place makes the row counts simple to check.
- **One notebook with its own pipeline per dataset.** This is how F06 started. Replaced by the shared flow because the notebooks were nearly identical.

## Consequences
- Bronze can always be compared with the source, and Silver can be rebuilt from it.
- Bronze columns are not ready for analysis.
- The listings notebook still has its own older copy of the pipeline, so a change to loading must be made in two places.
- Seven tables cost quota even when nobody reads them. The calendar has 8,048,251 rows and no Silver table. On 2026-12-21 the owner decided to stop loading the calendar and the two summary files. Their loading code was removed on 2026-12-23 (F11), so four files are loaded now.
