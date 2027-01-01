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

## Stages

| Stage | What it delivers | Status |
| --- | --- | --- |
| 1. Data platform | 60 cities from raw files to tested Gold tables, released after approval, with transport distances | Live |
| 2. Metric layer | Prices in CAD and 12 metrics, each defined once. Left: a test of how well an AI model picks the right metric | Live |
| 3. First app | The numbers in a small app, without AI | Next |
| 4. Travel guides and search | Documents with known usage terms, cut into pieces that can be cited, and measured search quality | Planned |
| 5. AI assistant | Answers that combine numbers and documents, tested for right answers and safe refusals | Planned |
| 6. Full app and demo | Chat in the app, a demo video and an article | Planned |

The work behind each stage is in the [merged pull requests](https://github.com/Liao993/trippilot/pulls?q=is%3Apr+is%3Amerged).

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
