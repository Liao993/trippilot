# ADR-018: Stops come from OpenStreetMap

Status: Accepted, 2026-12-25
Feature: https://app.notion.com/p/43f2e2445404807987ddf8b86fafb514

## Context
Every listing should show how far it is from a station or tram stop, and from the airport
and main station a traveller arrives at, for 60 cities, at no cost.

## Decision
- One source: OpenStreetMap, asked through an Overpass server, once per city.
- Stations for train, subway, light rail and monorail, and tram stops. No bus stops.
- Airports and main stations are a checked list in `config/transport.yml`.
- Heritage and museum stops that the map does not tag as such are listed there too
  (`not_public`, or `public_rail: false` for a city with no passenger rail).
- The owner runs the download. The answer is saved unchanged per city and date, like the
  Airbnb files (ADR-003).

## Alternatives
- Each city's timetable files (GTFS): 60 publishers and 60 licences.
- Picking airports and main stations from the map: it has many small airfields, and nothing
  marks the main station reliably.

## Consequences
- ODbL: the app shows the credit, and a published copy of the data keeps the same licence.
  The files never go into the public repo.
- Some cities are mapped less completely. The count per city is printed to show it.
- A refresh is a new download into a new date folder.
