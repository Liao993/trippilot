# ADR-017: A neighbourhood is (group, name)

- **Status:** Accepted
- **Date:** 2026-12-24
- **Feature:** F13.3, load all cities

## Context
Neighbourhoods were identified by city and name. Lisbon lists "Ventosa" twice, in the
groups Alenquer and Torres Vedras, so both were rejected and the city failed. Berlin
failed because a fully blank line in its list was counted as a neighbourhood.

## Decision
A neighbourhood is (group, name): for shape merging, pairing, the location check, the
key and the Gold listing join. The key stays `city|name`; only a name listed in more
than one group gets `city|group|name`. Listings Silver keeps
`neighbourhood_group_cleansed` again. The same name twice in one group still fails.
A fully blank list row is not a listed neighbourhood; it stays in the rejected table.

## Alternatives
- Put the group in every key: simpler rule, but changes all keys and reloads every city.
- Edit the source files or add a date folder: breaks ADR-003.

## Consequences
- Other cities keep their keys and need no rerun. Their listing group stays empty until
  their next load.
- If a later snapshot makes a name shared, that name's key changes.
- Pairing needs the list and the boundary file to agree on the group. They do in all 30
  September 2026 downloads.
