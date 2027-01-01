# Project plan

Updated January 2027. What is built today is described in [architecture.md](architecture.md),
and the reasons behind it in the [decision records](decisions/).

## Goal

A traveller asks where to stay and what to do, and gets an answer that uses real listing
numbers and cites travel documents. It runs on Databricks Free Edition at no cost and is a
non-commercial learning project.

- **Structured data:** Inside Airbnb listings and neighbourhoods for 60 cities, plus train,
  subway and tram stops, main stations and airports from OpenStreetMap.
- **Unstructured data (planned):** English travel documents: Wikivoyage, official visitor
  guides and transport guides.
- **Out of scope:** booking, live prices, route planning, weather, opening hours and
  translation.

## Features

| ID | Feature | Status | Pull requests |
| --- | --- | --- | --- |
| F01 | Project structure and a first Toronto pipeline | Done |  |
| F02 | Databricks foundation: catalogs, schemas, table names | Done | [#10](https://github.com/Liao993/trippilot/pull/10), [#11](https://github.com/Liao993/trippilot/pull/11), [#12](https://github.com/Liao993/trippilot/pull/12) |
| F03 | Automatic checks on every pull request | Done | [#13](https://github.com/Liao993/trippilot/pull/13), [#14](https://github.com/Liao993/trippilot/pull/14), [#15](https://github.com/Liao993/trippilot/pull/15) |
| F04 | Source files kept unchanged and identified by their hash | Done | [#16](https://github.com/Liao993/trippilot/pull/16), [#17](https://github.com/Liao993/trippilot/pull/17), [#18](https://github.com/Liao993/trippilot/pull/18) |
| F05 | Listings in Bronze, with safe reruns | Done | [#19](https://github.com/Liao993/trippilot/pull/19), [#20](https://github.com/Liao993/trippilot/pull/20), [#21](https://github.com/Liao993/trippilot/pull/21) |
| F06 | Calendar and reviews in Bronze (no longer loaded) | Done | [#24](https://github.com/Liao993/trippilot/pull/24), [#25](https://github.com/Liao993/trippilot/pull/25), [#26](https://github.com/Liao993/trippilot/pull/26), [#29](https://github.com/Liao993/trippilot/pull/29) |
| F07 | Neighbourhoods in Bronze, and a separate test catalog | Done | [#32](https://github.com/Liao993/trippilot/pull/32), [#33](https://github.com/Liao993/trippilot/pull/33), [#34](https://github.com/Liao993/trippilot/pull/34), [#35](https://github.com/Liao993/trippilot/pull/35), [#36](https://github.com/Liao993/trippilot/pull/36) |
| F08 | One registry that decides which cities run | Done | [#37](https://github.com/Liao993/trippilot/pull/37) |
| F09 | Listings in Silver: typed, checked, rejected rows kept | Done | [#38](https://github.com/Liao993/trippilot/pull/38), [#39](https://github.com/Liao993/trippilot/pull/39), [#40](https://github.com/Liao993/trippilot/pull/40), [#41](https://github.com/Liao993/trippilot/pull/41), [#42](https://github.com/Liao993/trippilot/pull/42), [#43](https://github.com/Liao993/trippilot/pull/43) |
| F10 | Gold tables with dbt | Done | [#45](https://github.com/Liao993/trippilot/pull/45), [#47](https://github.com/Liao993/trippilot/pull/47), [#48](https://github.com/Liao993/trippilot/pull/48), [#49](https://github.com/Liao993/trippilot/pull/49) |
| F11 | Cleanup and local setup | Done | [#54](https://github.com/Liao993/trippilot/pull/54), [#55](https://github.com/Liao993/trippilot/pull/55), [#56](https://github.com/Liao993/trippilot/pull/56), [#57](https://github.com/Liao993/trippilot/pull/57) |
| F12 | One pipeline from download to production, released after approval | Done | [#61](https://github.com/Liao993/trippilot/pull/61), [#62](https://github.com/Liao993/trippilot/pull/62), [#63](https://github.com/Liao993/trippilot/pull/63), [#64](https://github.com/Liao993/trippilot/pull/64), [#66](https://github.com/Liao993/trippilot/pull/66), [#67](https://github.com/Liao993/trippilot/pull/67), [#68](https://github.com/Liao993/trippilot/pull/68), [#69](https://github.com/Liao993/trippilot/pull/69) |
| F13 | First 30 cities and a data quality dashboard | Done | [#75](https://github.com/Liao993/trippilot/pull/75), [#76](https://github.com/Liao993/trippilot/pull/76), [#77](https://github.com/Liao993/trippilot/pull/77), [#78](https://github.com/Liao993/trippilot/pull/78), [#79](https://github.com/Liao993/trippilot/pull/79), [#80](https://github.com/Liao993/trippilot/pull/80), [#82](https://github.com/Liao993/trippilot/pull/82) |
| F14 | 60 cities, and the distance from each rental to a train | Done | [#89](https://github.com/Liao993/trippilot/pull/89), [#90](https://github.com/Liao993/trippilot/pull/90), [#91](https://github.com/Liao993/trippilot/pull/91), [#92](https://github.com/Liao993/trippilot/pull/92), [#93](https://github.com/Liao993/trippilot/pull/93), [#94](https://github.com/Liao993/trippilot/pull/94), [#95](https://github.com/Liao993/trippilot/pull/95), [#96](https://github.com/Liao993/trippilot/pull/96), [#97](https://github.com/Liao993/trippilot/pull/97) |
| F15 | Prices in CAD and a metric layer. Left: a test of how well an AI model uses it | In progress | [#107](https://github.com/Liao993/trippilot/pull/107), [#108](https://github.com/Liao993/trippilot/pull/108), [#109](https://github.com/Liao993/trippilot/pull/109) |
| F16 | First app, numbers only | Planned |  |
| F17 | Toronto travel documents, with their usage terms | Planned |  |
| F18 | Documents parsed and cut into pieces that can be cited | Planned |  |
| F19 | Search index | Planned |  |
| F20 | Search quality, measured with test questions | Planned |  |
| F21 | Travel guides for all cities | Planned |  |
| F22 | AI assistant that combines numbers and documents | Planned |  |
| F23 | Assistant tested for right answers and safe refusals | Planned |  |
| F24 | Full app with chat | Planned |  |
| F25 | Demo video and article | Planned |  |

## Main choices

- Two environments: dev holds small samples, and prod holds the full data and is written only
  by an approved release.
- Medallion layers: PySpark up to Silver, dbt for Gold, then each metric defined once.
- A small app early, to find access and quota problems before the AI parts are built.
- Retrieval with Databricks AI Search, and an assistant that answers only with evidence.

## Targets

- Search finds the right page in the top 5 for at least 80% of the test questions.
- The assistant gives a correct, sourced answer to at least 80% of the test questions, and
  refuses the ones it should refuse.
- Nothing reaches production without an approval, and the cost stays at USD 0.
