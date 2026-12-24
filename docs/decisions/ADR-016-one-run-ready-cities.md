# ADR-016: One job run for all cities, and Gold reads only ready cities

- **Status:** Accepted
- **Date:** 2026-12-24
- **Feature:** F13.1, load all cities

## Context
The release ran the whole job once per city, so Gold was rebuilt once per city,
every city was processed again each time, and the first failed city stopped the rest.

## Decision
One run does three tasks: Silver for all cities one after another, dbt once, then
the checks. A city runs only when its newest files differ from the last successful
run; the `all` choice runs every city, for when a rule changes. A city gets a
`ready` row in `bronze.load_log` only when its Silver rows add up, and the dbt
staging views read only ready cities. Failed cities are named at the end.

## Alternatives
- One job run per city: simple, but pays a start and a Gold rebuild per city.
- Cities in parallel: does not save quota, and runs could collide in the same tables.
- Incremental Gold: not needed until a full rebuild is measured as too slow.

## Consequences
- The first run after this change processes every city once.
- A rerun that fails takes that city's date out of Gold until it succeeds.
- A dbt test that fails still stops Gold for all cities.
