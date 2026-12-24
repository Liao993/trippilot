# ADR-014: Store files in the raw schema, one folder per city and date

Status: Accepted, 2026-12-23. Updates [ADR-003](ADR-003-immutable-source-files.md).
Feature: [F12 Pre-plan](https://app.notion.com/p/43f2e244540480dfb403e844e8b0a975)

## Context
Files were copied to a staging folder and landed under names that held their hash. Every step then needed the manifest to find a file.

## Decision
Files live at `/Volumes/<catalog>/raw/airbnb/<city>/<date>/` under their published names. The date folder is the snapshot date. A landed file never changes; the load log holds its hash.

## Alternatives
- **Keep hash-named copies.** Rejected: more code, and the path says nothing to a reader.
- **No date folder.** Rejected: a newer file would overwrite the old one, and the neighbourhood files carry no date inside.

## Consequences
Nothing stops someone from overwriting a file in the volume. The loader notices it, because the hash no longer matches the log.
