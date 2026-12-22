# ADR-005: Rewrite one city and snapshot at a time

Status: Accepted, 2026-11-14 (recorded 2026-12-22)
Feature: F05.2 and F05.3 Listings Bronze (PRs [#20](https://github.com/Liao993/trippilot/pull/20), [#21](https://github.com/Liao993/trippilot/pull/21)), reused by Silver in F09 (PRs [#38](https://github.com/Liao993/trippilot/pull/38), [#41](https://github.com/Liao993/trippilot/pull/41))

## Context
Loads fail and get rerun. A rerun must not create duplicates or touch another city or snapshot.

## Decision
- Write each load with Delta `replaceWhere`, limited to one city and one snapshot date. The replacement is a single atomic step.
- The same file again is skipped. A new snapshot is added beside the old ones.
- A corrected file for a snapshot that is already loaded is blocked until someone sets `force_reload`.

## Alternatives
- **Delete the old rows, then append the new ones.** This was the earlier version. Replaced because a failure between the two steps leaves the data missing.
- **Replace corrected files automatically.** Rejected so that a change to loaded data is always a deliberate act.
- **Keep several versions of a snapshot in Bronze.** Not done. Bronze holds one current version, and older files stay in the landing folder.

## Consequences
- Reruns are safe, and one city can be reloaded alone.
- `replaceWhere` does not manage column changes. Removing Silver columns in F09.1 meant dropping and rebuilding the tables, and adding columns needed `ALTER TABLE`.
- dbt Gold tables are rebuilt in full. That is fine for one city and should be checked again when more cities are added.
