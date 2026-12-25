# ADR-019: A listed name with no area and no listing is not a neighbourhood

Status: Accepted, 2026-12-25
Feature: https://app.notion.com/p/43f2e2445404807987ddf8b86fafb514

## Context
Tasmania's list holds statistical placeholders ("No usual address", "Unincorporated Tas")
that have no area in the boundary file. The release counted them as neighbourhoods and
would fail the whole city.

## Decision
A listed name is expected in Silver only when it has an area or a listing is in it. A name
with neither stays in the rejected table. A name with listings but no area still fails.
`just check-files` applies the same rule.

## Alternatives
- Edit the source file: breaks ADR-003.
- A list of names to ignore per city: has to be maintained by hand for each new file.

## Consequences
A real neighbourhood with no area and no listing yet would be left out without failing. It
is still visible in the rejected table and in the check's note.
