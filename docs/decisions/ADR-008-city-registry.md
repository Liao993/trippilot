# ADR-008: Control which cities run from one registry

Status: Accepted, 2026-11-24 (recorded 2026-12-22)
Feature: F08 Multi-city control plane (PR [#37](https://github.com/Liao993/trippilot/pull/37))

## Context
The goal is many cities, but the first notebooks had Toronto written into them. City names can change or be spelled in different ways, and Free Edition cannot load everything at once.

## Decision
- `config/city_registry.yml` gives every city a permanent `city_id` with its country, currency and time zone. It is the only place a city is turned on or off.
- `config/project.yml` lists the datasets for each city.
- A run handles one registered city and dataset. An unknown city, a disabled city or an unknown dataset stops with an error.

## Alternatives
- **Use the city name as the key.** Rejected because a renamed city would break the link to its older data.
- **Keep Toronto as the default in the code.** Rejected because every new city would need code changes.
- **Load many cities in parallel.** Rejected because the free quota is limited.

## Consequences
- Adding a city with the same files should be configuration, not new code. This has only been tested with made-up cities. Toronto is the only real one.
- Currency comes from the registry, so prices always carry one. Nothing is converted between currencies.
- Two configuration files must agree, and CI checks that they do.
