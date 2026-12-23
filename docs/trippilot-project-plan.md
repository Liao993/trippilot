# TripPilot — Project Plan

> **Replaced on 2026-12-23** by [project-plan.md](project-plan.md). This old version will be
> removed in the F11 cleanup.

**Version:** 35.0
**Revised:** December 3, 2026
**Companion:** `trippilot-unified-build-guide.md`
**Document status:** project blueprint. It defines intended outcomes; `docs/progress.md` and the Notion Learning Journal record what is actually done.
**File naming:** from v35 the file names carry no version number. The version lives in this header, and Git keeps every earlier version (v34 at commit `8fb3afd`).

---

## What changed in v35

| Area | v34 | v35 | Why |
|---|---|---|---|
| F10 subfeatures | F10.1 spike · F10.2 Gold models · F10.3 tests & docs | F10.1 spike (done) · **F10.2 neighbourhood reference & geometry Silver** · F10.3 Gold models with tests · F10.4 docs & CI | `dim_neighbourhood` is checked against the official list, so that list must be in Silver first; geometry is small and enables density and a location check |
| Reviews | Backlog | **New M10: review insights & data-impact experiment** (F21–F23), after the agent's baseline evaluation | Reviews are the richest AI data; adding them after a measured baseline shows how much better data improves the agent |
| Showcase | M10 (F21–F22) | **M11 (F24–F25)** | Renumbered to follow the review experiment, which becomes part of the story |
| Calendar | Backlog | Backlog as a *date availability filter*, with explicit caveats | Calendar has availability only: no price, and "unavailable" mixes booked and host-blocked |
| Doc file names | `...-v34.md` | `trippilot-project-plan.md`, `trippilot-unified-build-guide.md` | Prompts, Genie instructions and Notion links never need a version update again |

## What changed in v34 (history)

| Area | v33 | v34 | Why |
|---|---|---|---|
| Platform | Databricks for data; local tools for AI | Everything runs in Databricks Free Edition | One free environment; no local AI infrastructure to maintain |
| Builder | ChatGPT guidance + AI coding agent | Claude plans, reviews and documents; Genie Code builds | Genie Code runs inside the workspace, next to the data |
| Semantic layer | Local MetricFlow | Unity Catalog metric views | Native, free, and directly consumed by Genie |
| Structured Q&A | Custom Python tools over MetricFlow | Genie space over Gold + metric views | Genie is the governed natural-language interface to the numbers |
| Vector search | Chroma + Sentence Transformers (local) | Databricks AI Search (one free endpoint) | No separate vector database; governed by Unity Catalog |
| LLM | Local Ollama | Databricks Foundation Model APIs (free quota) | No local hardware dependency |
| App | Local Streamlit | Streamlit as a Databricks App + demo video | Free hosting; video is the reliable showcase |
| Roadmap | 29 features in 6 parts | 10 milestones, 2–3 features each (11 from v35) | Easier to track, explain and finish |
| Documentation | Notion as a link layer | Notion Learning Journal: what, why, result, concepts, interview story | Built for understanding and interview prep |
| Scope | Calendar/reviews/spatial Silver before Gold | Toronto listings end to end first; the rest is backlog | Show the full product before widening coverage |

---

## 1. Vision

**TripPilot** is an AI travel discovery and planning assistant built on a governed Databricks lakehouse.

It helps a traveller:
- find and compare Airbnb listings in a city;
- understand neighbourhoods through consistent metrics (supply, price, room-type mix);
- learn what official destination guides recommend, with citations; and
- turn both into a short, honest trip outline.

> TripPilot combines observed Airbnb data with official visitor information. It compares options, explains where every answer came from, and says what it cannot verify.

TripPilot is not a booking platform, a live-availability service or a navigation tool.

### Portfolio objective

Show, end to end, that I can:
1. build a reliable, auditable ingestion and Medallion pipeline (data engineering);
2. turn it into trusted Gold products and governed metrics (analytics engineering);
3. put a natural-language analytics layer on top (Genie);
4. build a cited document-retrieval pipeline (RAG); and
5. combine both in an evaluated AI agent and app.

Target roles: Analytics Engineer, Senior Data Analyst, Data Engineer.

---

## 2. What users can ask

| Question type | Example | Answered by |
|---|---|---|
| Accommodation search | "Two-bedroom entire homes under $200 in Toronto" | Genie over Gold |
| Neighbourhood metrics | "Which neighbourhoods have the highest median price?" | Genie over metric views |
| Destination knowledge | "What does the official guide recommend for families?" | RAG over official documents |
| Combined planning | "Where should I stay for a 3-day trip focused on museums?" | Agent: Genie + RAG |

### Truthfulness rules (product-level)

- Inside Airbnb is an observation snapshot, not live inventory. Calendar data is not confirmed bookings.
- Prices are observed, in the source currency, for a specific snapshot date.
- A brochure does not prove an attraction is open today.
- Accessibility claims need specific source evidence.
- No routing, live hours, weather, transit or booking.
- When evidence is missing or stale, say so and don't guess.

---

## 3. Principles

1. **Medallion is the core.** Bronze keeps source evidence, Silver standardizes and validates, Gold serves business questions.
2. **Gold and metrics are separate.** Gold tables define grain; metric views define how a number is calculated.
3. **Numbers come from SQL, words come from documents.** Genie answers measurable questions; RAG answers documentary ones.
4. **The LLM does not own business logic.** Tables, metric views and retrievers compute; the model interprets and explains.
5. **Provenance is part of the product.** Every row, metric and passage traces back to a source and snapshot.
6. **Idempotent by default.** Reruns are safe; full reloads are explicit.
7. **Free tier shapes the design.** No paid service is ever required.
8. **Finish vertically, then widen.** One city and one dataset all the way to the app before more cities or datasets.
9. **Evaluate before adding complexity.** Reranking, hybrid search and multi-step agents must solve a measured problem.

---

## 4. Sources

### 4.1 Inside Airbnb (structured)

Seven files per city snapshot: detailed listings, calendar, reviews, summary listings, summary reviews, neighbourhoods CSV and neighbourhood GeoJSON. All seven are already in Bronze for Toronto (snapshot 2026-09-16).

How each Airbnb file is used:

| File | Holds | Use in TripPilot |
|---|---|---|
| Detailed listings | One row per listing: price, room type, size, scores, availability windows | Core of Gold, Genie and the agent (M5–M7) |
| Neighbourhoods CSV + GeoJSON | Official neighbourhood list and boundary shapes | Reference for `dim_neighbourhood`, location check, density (F10.2) |
| Reviews | Review date, reviewer, free-text comments | Review insights: themes per neighbourhood (M10) |
| Calendar | Listing × date for 365 days: `available`, min/max nights. **No price** | Backlog: date availability filter only |
| Summary listings/reviews | Thin copies of the detailed files | Not used beyond Bronze |

Calendar caveat: `available = false` means booked **or** blocked by the host. It is never presented as bookings, occupancy or revenue.

Rules: keep source URL, snapshot, file hash, licence (CC BY 4.0 — re-verify against the current data policy) and run identity; never union summary and detailed files; treat snapshots as periodic observations, not CDC.

References: https://insideairbnb.com/get-the-data/ · https://insideairbnb.com/data-policies/

### 4.2 Official destination knowledge (unstructured)

Official tourism guides, attraction and museum publications, park and government visitor information, and approved official web pages. No blogs, forums or social posts.

Each document keeps: publisher, URL, city, document type, publication date, retrieval date, licence/terms decision and content hash. Retrieved text is untrusted evidence, never instructions.

---

## 5. Architecture

```text
INGEST & MODEL (Databricks Free Edition, serverless)
Inside Airbnb files
  -> acquisition + source manifest + availability ledger        [done]
  -> Bronze Delta (source-faithful, 7 datasets)                  [done]
  -> Silver Delta (contract-driven, validated, reconciled)       [listings done]
  -> Gold (dbt Core on Databricks SQL)                           [M6]
  -> Unity Catalog metric views                                  [M6]

ANALYTICS
  -> Genie space over Gold + metric views                        [M7]

KNOWLEDGE
Official PDFs / pages
  -> document registry + parsing to Delta                        [M8]
  -> chunk table -> AI Search index (managed embeddings)         [M8]

APP & AI
Databricks App (Streamlit)
  -> agent (Python, MLflow tracing)                              [M9]
       -> Genie tool (structured numbers)
       -> retriever tool (cited passages)
       -> Foundation Model API (reasoning + response)

DELIVERY
GitHub (Git folder in workspace) -> GitHub Actions CI -> Asset Bundle job
```

### 5.1 Technology choices

| Layer | Choice | Responsibility |
|---|---|---|
| Lakehouse | Databricks Free Edition, Delta, Unity Catalog | Storage, governance, serverless compute |
| Bronze/Silver | PySpark + YAML contracts | Source-faithful ingestion, contract-driven validation |
| Gold | dbt Core + dbt-databricks | Modular SQL models, tests, docs |
| Metrics | Unity Catalog metric views | Governed metric definitions |
| Analytics Q&A | Genie space | Natural-language questions over Gold |
| Vector search | Databricks AI Search (1 endpoint) | Delta Sync index over the chunk table |
| LLM | Databricks Foundation Model APIs | Agent reasoning and answers |
| Agent | Python + MLflow (tracing, evaluation) | Tool routing, grounded answers |
| App | Databricks App (Streamlit) | User interface |
| Orchestration | Databricks Asset Bundle + Workflow job | Repeatable pipeline runs |
| Source control/CI | GitHub + GitHub Actions | Review, lint, tests, contract checks |
| Builder | Genie Code (in-workspace) | Writes and runs code |
| Planner/reviewer | Claude | Plans, prompts, reviews, documents |

### 5.2 Free-tier policy

The project must never require a paid service. Free Edition limits that shape the design (check before each milestone; they change):

- serverless compute only, with daily fair-use quotas;
- one AI Search endpoint with one search unit;
- Databricks Apps stop after 24 hours and must be restarted;
- one Lakebase project (not used unless the app needs saved state);
- restricted outbound internet: download source files locally and upload them;
- no SLA: the GitHub repo, README and demo video are the durable showcase.

Free Edition is for personal, non-commercial use.

### 5.3 Environment contract

| Purpose | Catalog | Schemas |
|---|---|---|
| Canonical development data | `trippilot_dev` | `bronze`, `silver`, `gold`, `ops` (+ `knowledge` from M8) |
| Isolated test data | `trippilot_test` | `bronze`, `silver`, `ops` (+ `gold`, `knowledge` when a feature needs them) |

Destinations are always resolved through `src/common/environment.py`. Never use `_test` table suffixes.

---

## 6. Data design

### 6.1 Bronze (done)
Immutable source identity, raw values, provenance, idempotent loads.

### 6.2 Silver (listings done; neighbourhoods F10.2; reviews M10; calendar backlog)
Typed contract, reason-coded rejects, deterministic duplicate policy, no silent loss, verified reconciliation.

- **Neighbourhood reference & geometry (F10.2):** one row per neighbourhood with name, group and boundary; listings checked to fall inside their stated neighbourhood (a warning, not a reject).
- **Reviews (F21):** reviewer names and IDs removed; review rows attached to several listings de-duplicated; automatic system notes (e.g. host cancellations) excluded.

### 6.3 Gold (M6)

| Product | Grain | Answers |
|---|---|---|
| `fct_listing_snapshot` | one listing per city/snapshot | search, filters, listing detail |
| `dim_neighbourhood` | one neighbourhood per city | names, stable keys, area; built from validated listing names and tested against the official list in neighbourhood Silver |
| `agg_neighbourhood_profile` | one neighbourhood per city/snapshot | supply, median price, room-type mix |
| `agg_city_profile` | one city per snapshot | city-level summary and coverage |

Sourced only from Silver: validated listings plus the neighbourhood reference (F10.2). Every model has a documented grain, keys, tests and column comments (Genie reads comments).

### 6.4 Metrics (M6)

Unity Catalog metric views define: `listing_count`, `median_observed_nightly_price`, `average_observed_nightly_price`, `entire_home_share`, `average_review_score`, `review_count`. Each documents grain, filters, currency, null treatment and caveats. A metric is not published until it reconciles with a trusted SQL query.

---

## 7. Knowledge and RAG design (M8)

1. Register each official document with its rights decision.
2. Parse PDF/HTML into a Delta table with page and heading context.
3. Chunk by heading/section; keep document, page, city and date metadata on each chunk.
4. Sync the chunk table into an AI Search index with managed embeddings.
5. Retrieve with city/document-type filters; answer only from retrieved evidence, with citations; abstain when evidence is weak.
6. Evaluate retrieval separately from answer quality, on a small labelled question set.

---

## 8. Agent and app design (M9)

- **Tools:** `ask_genie` (structured questions) and `search_destination_docs` (retrieval). No arbitrary model-generated SQL outside Genie.
- **Flow:** plain Python first; add a graph framework only if multi-step state requires it.
- **Context:** destination, trip length, interests and budget only; user can reset.
- **Observability:** MLflow tracing on every tool call; no secrets or personal data in traces.
- **App:** Streamlit Databricks App with chat, sources panel and data caveats.

## 8a. Review insights and the data-impact experiment (M10)

1. **Reviews Silver:** privacy-minimized, de-duplicated review text.
2. **AI theme tagging:** Databricks AI functions tag recent reviews (for example the last 12 months, to fit free quotas) with themes such as quiet, walkable, clean, noisy, safe.
3. **Gold:** `agg_neighbourhood_review_themes` (themes and their share per neighbourhood) exposed to Genie and the agent.
4. **Experiment:** F20 records the agent's baseline score on a fixed question set before reviews exist. F23 re-runs the same set after M10 and reports the difference: *how much does better data engineering improve the AI?*

Reviews are opinions, not facts: answers attribute them ("guests often mention…") and never present them as verified.

---

## 9. Roadmap — milestones and features

A **milestone** is a demonstrable result. Each has 2–3 **features**; each feature has 2–4 **subfeatures** (one reviewable increment each).

### Completed

| Milestone | Features (v33 IDs kept) | Result |
|---|---|---|
| **M1 Foundation & CI** | F02 Databricks foundation · F03 CI and validation | Catalogs, schemas, test/dev isolation; GitHub Actions lint, tests, contract and notebook checks |
| **M2 Source acquisition** | F04 Acquisition and manifest | Immutable landing, file hashing, source manifest, rerun controls |
| **M3 Airbnb Bronze** | F05 Listings · F06 Calendar & reviews · F07 Summary & neighbourhoods | All 7 Toronto datasets in Bronze (8M+ calendar rows), shared Bronze flow, availability ledger |
| **M4 Multi-city control plane** | F08 City registry and control plane | Registry-driven, per-city/dataset idempotent ingestion and coverage report |
| **M5 Listings Silver** | F09 Listings Silver (F09.1 contract · F09.2 validation · F09.3 verification) | 22,050 listings typed, validated (14 reason-coded rules), reconciled with no silent loss |

### Upcoming

| Milestone | Features | Demonstrates |
|---|---|---|
| **M6 Gold & metrics** | F10 Gold products (dbt): F10.1 spike (done) · F10.2 neighbourhood reference & geometry Silver · F10.3 Gold models with tests · F10.4 docs & CI — then F11 Metric views & glossary · F12 Pipeline orchestration (bundle + job) | Analytics engineering: grain, tests, governed metrics, automation |
| **M7 Genie analytics** | F13 Genie space · F14 Genie benchmark evaluation | Natural-language analytics with trusted answers |
| **M8 Destination knowledge (RAG)** | F15 Document registry & parsing · F16 Chunking & AI Search index · F17 Retrieval evaluation | Unstructured data engineering and retrieval quality |
| **M9 TripPilot agent & app** | F18 Agent with Genie + retriever tools · F19 Databricks App · F20 Agent evaluation & safety | Evaluated AI application on governed data |
| **M10 Review insights & data-impact experiment** | F21 Reviews Silver · F22 AI theme tagging & Gold themes · F23 Before/after agent evaluation | LLM enrichment of unstructured data; measured impact of data engineering on AI |
| **M11 Showcase** | F24 README & architecture · F25 Demo video & article | Portfolio delivery |

### v33 → v34 ID map

v33 IDs F01–F09 are unchanged. v33 F10–F29 are retired; their useful scope moved as follows:

| v33 | v34 |
|---|---|
| F13 Gold | F10 |
| F14 MetricFlow | F11 (metric views) |
| F15–F17 services, Streamlit, structured assistant | F13 Genie, F18–F19 agent and app |
| F18 structured AI evaluation | F14, F20 |
| F19–F25 RAG | F15–F17 |
| F26 multi-tool planning | F18 |
| F29 production readiness | F12, F24–F25 (v35) |
| F10–F12 other Silver, F27–F28 MCP | Backlog |

v35 renumbering: v34 F21–F22 (Showcase) became F24–F25; F21–F23 are the new review features.

### Backlog (only after M11, or when a feature needs it)

Calendar Silver + date availability filter (availability only; no price; booked vs blocked unknown) · summary files Silver · cross-file monitoring and snapshot history · snapshot-change Gold · more cities (20, then 50+) · Lakebase app state · MCP server · Agent Bricks evaluation.

---

## 10. Quality and evaluation

- **Data:** contracts, idempotency, row reconciliation, uniqueness, dbt tests, metric-vs-SQL reconciliation.
- **Genie:** a versioned benchmark of ~20 questions with expected SQL results.
- **RAG:** retrieval hit rate on labelled questions, citation accuracy, abstention on unanswerable questions.
- **Agent:** correct tool choice, grounded answers, prompt-injection resistance, latency; tracked with MLflow evaluation.

---

## 11. Out of scope

Booking or payments · live availability or guaranteed prices · routing, transit, weather, live opening hours · restaurants and events aggregation · embedding raw Airbnb listing rows into the vector index (reviews are summarized into Gold themes instead) · presenting calendar availability as bookings or occupancy · paid APIs, dbt Cloud or paid hosting · fine-tuning models · multi-agent systems without a measured need.

---

## 12. Documentation and change control

| Where | What lives there |
|---|---|
| **This plan** | Purpose, scope, architecture, technology, roadmap |
| **Unified Build Guide** | How each feature is planned, built, verified and closed; standards; feature specs |
| **Repo** (`contracts/`, `docs/decisions/`, code, tests) | Technical truth: contracts, decisions, implementation |
| **`docs/progress.md`** | One status row per feature + current next action |
| **Notion Learning Journal** | Plain-language understanding: what, why, result, concepts, interview story |
| **Claude Project** | Copies of this plan and the build guide for planning sessions |

Changes to milestones, feature IDs, technology or acceptance criteria update both documents together (bump the version in each header) and are recorded in the Notion Decision Log.

### References
- Databricks Free Edition limits: https://docs.databricks.com/aws/en/getting-started/free-edition-limitations
- Genie Code instructions: https://docs.databricks.com/aws/en/genie-code/instructions
- Inside Airbnb: https://insideairbnb.com/get-the-data/
