# TripPilot

**An AI travel discovery and planning assistant built on a governed Databricks lakehouse.**

TripPilot helps a traveller find and compare Airbnb listings in a city, understand
neighbourhoods through consistent metrics (supply, price, room-type mix), and — in later
milestones — ask questions in natural language and get answers that cite where every number
came from and say what cannot be verified.

TripPilot is not a booking platform, a live-availability service or a navigation tool.
It is a personal learning project: the whole platform runs on **Databricks Free Edition**,
built feature by feature with contracts, tests and CI in front.

## Status (2026-12)

Milestones M1–M6 are complete (features F02–F10.4): foundation, CI, source acquisition,
Bronze, Silver and Gold layers. F11 (cleanup and local setup) is in progress. Current data:
**Toronto, snapshot 2026-09-16**, from [Inside Airbnb](https://insideairbnb.com/).

* **Done:** environment separation (test/dev catalogs), CI gates, hash-identified immutable
  source landing, 4 Bronze products, listings + neighbourhoods Silver with reason-coded
  validation, and a dbt-built Gold layer with tests and documented columns.
* **Next:** local setup, then an automatic pipeline, more cities, and an assistant that
  cites its sources. See the [project plan](docs/project-plan.md).

## Architecture

```text
Inside Airbnb (Toronto, 2026-09-16)
  listings · reviews · neighbourhoods · geometry
        │  acquire_source_file: SHA-256 identity, staged copy verified, then landed
        ▼
UC Volume immutable landing  ──►  ops.source_file_manifest  (identity, licence, provenance)
        │                        ops ingestion manifest · run controls · coverage report
        ▼
BRONZE (PySpark, shared per-dataset flow)        ── source-faithful, row-quality tagged
        ▼
SILVER (PySpark, replaceWhere idempotent slices) ── typed contract, reason-coded
        │                                           validation, geometry, location check
        ▼
dbt staging views ──► GOLD: dim_neighbourhood · fct_listing_snapshot
                        agg_neighbourhood_profile · agg_city_profile
        ▼
Next: document retrieval · agent (planned)
```

Every layer is driven by YAML **contracts** in `contracts/` (validated in CI and at runtime)
and every table row carries provenance back to the exact landed file. Writes to test and dev
catalogs are controlled by an environment resolver; `trippilot_test` is the default and all
gates run against it.

## Verified data state (Toronto, snapshot 2026-09-16)

| Product | Rows | Result |
|---|---:|---|
| Bronze: listings | 22,050 | Passed |
| Bronze: reviews | 729,202 | Passed |
| Bronze: neighbourhoods (+ geometry) | 140 | Passed |
| Silver: listings accepted / rejected | 22,050 / 0 | Passed (test + dev) |
| Silver: neighbourhood reference | 140 (642.77 km² total) | Passed (test + dev) |
| Silver: listing location check | 22,050, all INSIDE | Passed (test + dev) |
| Gold: fct_listing_snapshot / dim_neighbourhood | 22,050 / 140 | 42/42 dbt tests pass |
| Gold: agg_neighbourhood_profile / agg_city_profile | 140 / 1 | 42/42 dbt tests pass |

The calendar and the two summary files were also loaded once, but nothing used them, so the
pipeline no longer loads them. Their old tables stay in Databricks until F12.

City profile at this snapshot: median listing price 161.0 CAD, average review score 4.79,
entire-home share 0.68, missing-price share 0.24 (kept with a warning, never filled).

## Repository layout

| Path | What it holds |
|---|---|
| `config/project.yml` | Environments, schemas, city × dataset registry, run controls |
| `contracts/` | Bronze/Silver/ops contracts (columns, quality rules, reason codes) |
| `src/common/` | Environment resolver, manifests, run controls, table setup, city registry |
| `src/airbnb/` | Acquisition, Bronze flow, Silver transforms, verification, geojson |
| `src/quality/` | Contract loader and config validation (CI + runtime gate) |
| `notebooks/` | Ops (acquire, setup, coverage) and per-product Bronze/Silver runbooks |
| `dbt/` | dbt project: staging views, Gold models, tests, docs (see `dbt/README.md`) |
| `tests/` | pytest suite (Spark tests are skipped without a Spark session) |
| `docs/` | Architecture, decision records, progress |
| `.github/workflows/lint-test.yml` | ruff, pytest, config + notebook validation, pip-audit, Gitleaks, dbt parse |

## Engineering practices

* **Contracts first:** every table's columns and quality rules are declared in YAML and
  validated by CI, so schema drift fails a build instead of a pipeline.
* **Immutable, hash-identified sources:** files land once with SHA-256 identities recorded
  in `ops.source_file_manifest`; manifests are append-only history.
* **Idempotent operations:** Bronze runs are guarded by run controls, Silver uses
  `replaceWhere` slice writes, and dbt rebuilds verified byte-identical via checksums.
* **Reason-coded quality:** Silver validation never silently drops rows — accepted and
  rejected tables with coded reasons (e.g. `MISSING_PRICE` kept as a warning).
* **Gated CI:** every PR runs ruff, the full pytest suite, config/notebook validation,
  dependency and secret scanning, and `dbt parse` against the pinned adapter.
* **Pinned tooling:** `dbt-databricks==1.13.1` (dbt Core 1.12.7); Python deps in
  `requirements.txt` / `requirements-dbt.txt`.

## Documentation

* [`docs/project-plan.md`](docs/project-plan.md) — goal, features and status
* [`docs/architecture.md`](docs/architecture.md) — what is built today, and the index of decisions
* [`docs/decisions/`](docs/decisions/) — one short record (ADR) per architecture decision
* [`docs/progress.md`](docs/progress.md) — status of each feature and open items
* `dbt/README.md` — the dbt project: layers, run path, evidence

## Data and licence

Source data is from [Inside Airbnb](https://insideairbnb.com/) (Toronto, get the data
listing, snapshot 2026-09-16), recorded in the manifest as **CC BY 4.0**. Project code is
for learning and portfolio purposes.
