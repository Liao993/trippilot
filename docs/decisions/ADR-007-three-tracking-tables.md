# ADR-007: Track files, availability and loads in three tables

Status: Superseded by [ADR-013](ADR-013-one-load-log.md), 2026-12-23
Feature: F04 (PR [#16](https://github.com/Liao993/trippilot/pull/16)), F07.3 (PR [#34](https://github.com/Liao993/trippilot/pull/34)) and F07.4 (PR [#35](https://github.com/Liao993/trippilot/pull/35))

## Context
When data is missing, there are three possible reasons: the publisher never released it, we never received it, or we received it and the load failed. By F07 there were also seven separate load tables, one per dataset.

## Decision
Keep one table per question, in the `ops` schema of each catalog:

| Table | Question |
| --- | --- |
| `source_file_manifest` | Which exact file did we receive? |
| `source_file_availability` | Did the publisher release it, and what is the proof? |
| `ingestion_manifest` | What happened when we loaded it? One row per file per run |

## Alternatives
- **One load table per dataset.** Used in F06. Replaced by one shared table because the tracking logic was repeated and would grow with every dataset.
- **Record a missing file in the source manifest.** Rejected because the manifest describes real files, and a file that was never published has no hash.
- **Store a "pending" status.** Rejected. A load that has not started has no row, so the coverage report works it out.

## Consequences
- A failed download is never confused with a file that does not exist.
- One failed dataset does not change the record of another.
- This is a lot of machinery for one city. The modules behind these tables hold over 1,700 lines of code. If more cities do not need the detail, simplify it in a new record.
