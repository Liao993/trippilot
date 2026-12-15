# TripPilot Progress

> One row per feature. Detail lives in PR descriptions; plain-language write-ups live in the Notion Learning Journal. Format defined in the Unified Build Guide §11.
> The full pre-v34 narrative ledger is preserved in Git history (last version at commit `63c430a`).

**Current milestone:** M6 — Gold & metrics
**Next action:** F11 Metric views & glossary (planning moves to ChatGPT: see `docs/chatgpt-handoff.md`)
**Roadmap:** `docs/trippilot-project-plan.md` (v35) · **Workflow:** `docs/trippilot-unified-build-guide.md` (v35)

## Completed

| Milestone | Feature | Status | Merged | Result (one line) |
|---|---|---|---|---|
| M1 | F02 Databricks foundation | Done | PRs #10–#12, 2026-11-12 | `trippilot_dev` / `trippilot_test` catalogs, schemas, environment resolver |
| M1 | F03 CI and validation | Done | PRs #13–#15, 2026-11-12 | ruff, pytest, config/notebook validation, pip-audit, Gitleaks, merge protection |
| M2 | F04 Acquisition and manifest | Done | PRs #16–#18, 2026-11-13 | Hash-identified immutable landing, source manifest, run controls |
| M3 | F05 Listings Bronze | Done | PRs #19–#21, 2026-11-14 | Listings registered and loaded source-faithfully (22,050 rows) |
| M3 | F06 Calendar & reviews Bronze | Done | PRs #24–#26, #29, 2026-11-19 | Calendar 8,048,251 and reviews 729,202 rows; shared Bronze flow |
| M3 | F07 Summary & neighbourhood Bronze | Done | PRs #32–#36, 2026-11-24 | 4 more products, availability ledger, unified ingestion manifest, test catalog |
| M4 | F08 Multi-city control plane | Done | PR #37, 2026-11-24 | City registry, city × dataset registry, bounded selection, coverage report |
| M5 | F09.1 Listings Silver contract | Done | PRs #38–#40, 2026-11-27 | Typed contract with lineage; 22,050 rows, zero parse loss |
| M5 | F09.2 Silver business validation | Done | PRs #41–#42, 2026-11-30 | 14 reason-coded rules; 22,050 accepted / 0 rejected; MISSING_PRICE 5,290 kept as warning |
| M5 | F09.3 Silver verification | Done | PR #43, 2026-12-02 | Read-only verifier: 22,050 = 22,050 accepted + 0 rejected, deterministic, no writes |
| M6 | F10.1 dbt setup spike | Done | PR #45, 2026-12-03 | dbt task in a job on Free Edition (dbt-databricks 1.13.1); `gold.stg_silver__listings` 22,050 rows, 2 tests pass, idempotent rerun, test catalog only |
| M6 | F10.2 Neighbourhood reference & geometry Silver | Done | PR #47, 2026-12-03 | 140 neighbourhoods (642.77 km²); 22,050 listings location-checked, all INSIDE |
| M6 | F10.3 Gold models with tests | Done | PR #48, 2026-12-03 | `fct_listing_snapshot` 22,050 · `dim_neighbourhood` 140 · `agg_neighbourhood_profile` 140 · `agg_city_profile` 1 |
| M6 | F10.4 Docs & CI | Done | PR #49, 2026-12-03 | Column docs in Unity Catalog, `dbt parse` in CI, 42/42 dbt tests pass |

## Upcoming

| Milestone | Feature | Status |
|---|---|---|
| M6 | F11 Metric views & glossary | Planned |
| M6 | F12 Pipeline orchestration | Planned |
| M7 | F13 Genie space · F14 Genie benchmark | Planned |
| M8 | F15 Document registry & parsing · F16 Chunking & AI Search index · F17 Retrieval evaluation | Planned |
| M9 | F18 Agent · F19 Databricks App · F20 Agent evaluation & safety | Planned |
| M10 | F21 Reviews Silver · F22 AI theme tagging & Gold themes · F23 Before/after agent evaluation | Planned |
| M11 | F24 README & architecture · F25 Demo video & article | Planned |
| Backlog | Calendar Silver + date availability filter · summary Silver · monitoring · more cities · MCP | Backlog |

## Verified data state (Toronto, snapshot 2026-09-16)

| Product | Rows | Status |
|---|---:|---|
| Bronze: listings / listings summary | 22,050 / 22,050 | Passed |
| Bronze: calendar | 8,048,251 | Passed |
| Bronze: reviews / reviews summary | 729,202 / 729,202 | Passed |
| Bronze: neighbourhoods / geometry | 140 / 140 | Passed |
| Silver: `airbnb_listings_silver` | 22,050 | Passed (test and dev) |
| Silver: `airbnb_listings_silver_validated` / `_rejected` | 22,050 / 0 | Passed (test and dev) |
| Gold (test only): `stg_silver__listings` view | 22,050 | Passed (F10.1 spike) |

## Outstanding items

- Verify the registered licence (CC BY 4.0) against the current Inside Airbnb data policy. Manifest records are immutable, so a mismatch needs a documented remediation.
- The 2026-11-23 manifest records carry `retrieved_at_utc` at date precision only. If exact times are needed, re-register from the landed objects with a correction file.
- Availability recording is still code-first (no write UI); the coverage report shows it read-only.
- Legacy dev source-manifest rows carry `dataset = NULL` by design; new registrations tag it.
