# TripPilot: project plan (short version)

Confirmed 2026-12-23, updated 2026-12-25. This is the public summary. The full plan, with the details of every
feature, is the only master copy and lives in the owner's Notion workspace. If the two
differ, the Notion plan wins.

## Goal

A traveller asks where to stay and what to do, and gets an answer that uses real listing
numbers and cites travel documents. It runs on Databricks Free Edition at no cost and is a
non-commercial learning project.

- **Structured data:** Inside Airbnb listings, reviews and neighbourhoods, plus train,
  subway and tram stops from OpenStreetMap. Toronto first, then up to 60 cities.
- **Unstructured data:** English travel documents: Wikivoyage, official visitor guides and
  transport guides.
- **Out of scope:** booking, live prices, route planning, weather, opening hours and
  translation.

## Features

| ID | Feature | Status |
|---|---|---|
| F01–F10 | Foundation, CI, source files, Bronze, Silver and Gold layers for Toronto | Done |
| F11 | Cleanup, local setup and migration | Done |
| F12 | Automatic data pipeline, from download to production | Done |
| F13 | Load all cities (first 30) | Done |
| F14 | 30 more cities and transport data | In progress |
| F15 | Gold update and semantic layer | Planned |
| F16 | First app version, numbers only | Planned |
| F17 | Toronto document collection | Planned |
| F18 | Parse and chunk documents | Planned |
| F19 | Search index | Planned |
| F20 | Search evaluation | Planned |
| F21 | Guide documents for all cities | Planned |
| F22 | Agent | Planned |
| F23 | Agent evaluation and safety | Planned |
| F24 | Full app | Planned |
| F25 | Showcase | Planned |

## Main choices

- Two environments, dev (a small sample) and prod (full data, written only by an approved
  release).
- Medallion layers: PySpark up to Silver, dbt for Gold, then metrics defined once.
- Retrieval with Databricks AI Search, and an agent that answers only with evidence.
- A small app early, to find access and quota problems before the AI parts are built.

What is built today is described in [architecture.md](architecture.md), and the progress of
each feature in [progress.md](progress.md).
