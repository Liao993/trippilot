# TripPilot — Handoff to ChatGPT

**Date:** December 15, 2026
**Why this file exists:** planning, review and documentation move from Claude to ChatGPT.
ChatGPT writes briefs, Genie Code prompts and Notion pages; HN pastes prompts into
Databricks Genie Code. Nothing else about the project changes.

Read this file first, then `docs/trippilot-project-plan.md` (what and why) and
`docs/trippilot-unified-build-guide.md` (how). Where they mention "Claude", read "ChatGPT".

---

## 1. Where the project stands

**Done: M1–M5 and F10 (F02–F10.4).** Toronto, Inside Airbnb snapshot 2026-09-16.

| Milestone | What works |
|---|---|
| M1 Foundation & CI | `trippilot_test` / `trippilot_dev` catalogs, environment resolver, GitHub Actions gates |
| M2 Source acquisition | SHA-256 identified, immutable landing; append-only source manifest; run controls |
| M3 Airbnb Bronze | 7 datasets loaded source-faithfully (listings 22,050 · calendar 8,048,251 · reviews 729,202 · neighbourhoods 140) |
| M4 Multi-city control plane | City × dataset registry, bounded selection, coverage report |
| M5 Listings Silver | Typed contract, 14 reason-coded rules, 22,050 accepted / 0 rejected, read-only verifier |
| M6 (part) F10 Gold (dbt) | Neighbourhood + geometry Silver, location check; Gold `fct_listing_snapshot`, `dim_neighbourhood`, `agg_neighbourhood_profile`, `agg_city_profile`; 42/42 dbt tests; `dbt parse` in CI |

**Next action:** F11 Metric views & glossary (F11.1 glossary · F11.2 metric views,
verify Free Edition support first · F11.3 reconciliation against trusted SQL).

**Still to build:**

| Milestone | Features |
|---|---|
| M6 Gold & metrics | F11 Metric views & glossary · F12 Pipeline orchestration (Asset Bundle + job) |
| M7 Genie analytics | F13 Genie space · F14 Genie benchmark |
| M8 Destination knowledge (RAG) | F15 Document registry & parsing · F16 Chunking & AI Search index · F17 Retrieval evaluation |
| M9 Agent & app | F18 Agent · F19 Databricks App · F20 Agent evaluation & safety (baseline) |
| M10 Review insights | F21 Reviews Silver · F22 AI theme tagging & Gold themes · F23 Before/after evaluation |
| M11 Showcase | F24 README & architecture · F25 Demo video & article |

Specs for each feature are in the build guide §12. Open items are listed at the end of
`docs/progress.md`.

---

## 2. Key decisions (do not change without HN)

- **Databricks Free Edition only, zero spend.** Serverless, small sequential runs, one AI
  Search endpoint. No paid APIs, dbt Cloud or paid hosting.
- **Medallion:** Bronze keeps source evidence, Silver types and validates (every row
  accepted or rejected with a reason), Gold (dbt) answers business questions. Gold reads
  only Silver.
- **Environments:** every first run goes to `trippilot_test`; `trippilot_dev` only with
  HN's explicit approval. Catalogs are resolved through `src/common/environment.py`,
  never hard-coded.
- **Contracts first:** YAML in `contracts/` defines shapes and rules; code reads them.
- **Build in the workspace:** Genie Code builds in the Databricks Git folder linked to
  this repo. GitHub Actions is the CI gate (ruff, pytest, config/notebook validation,
  pip-audit, Gitleaks, dbt parse).
- **Pinned dbt:** dbt-databricks 1.13.1, run as a dbt task in a Databricks job.
- **Docs split:** repo holds technical truth; Notion holds plain-language learning pages.

## 3. Naming conventions

| Thing | Convention | Example |
|---|---|---|
| Work units | Milestone `Mx` → Feature `Fxx` → Subfeature `Fxx.y` | F11.2 |
| Branch | `feature/fxx-y-short-name` | `feature/f11-2-metric-views` |
| Commit | `Fxx.y <short summary>` | `F11.2 metric views over Gold` |
| Catalogs | `trippilot_test`, `trippilot_dev` | — |
| Silver tables | `<source>_<entity>_silver[_validated/_rejected]` | `airbnb_listings_silver_validated` |
| dbt | `stg_silver__*` staging; `fct_` / `dim_` / `agg_` in `gold` | `agg_city_profile` |
| Docs | No version in file names; version lives in the header | `trippilot-project-plan.md` (v35) |

---

## 4. The loop ChatGPT runs

1. **Brief** — feature brief (template: build guide §8). HN approves.
2. **Prompt** — one Genie Code prompt per subfeature (template: build guide §9).
3. **Build & verify** — HN pastes it into Genie Code; evidence in `trippilot_test`.
4. **Review** — HN pastes the PR diff or summary; ChatGPT reviews it against the brief.
5. **Close** — merge; one row in `docs/progress.md`; Notion page updated.

Always ask HN before: writes to `trippilot_dev`, force reloads, dropping or replacing
tables, deleting files, licence changes, anything that costs money.

---

## 5. Starter prompt for ChatGPT

Paste this as the first message of a ChatGPT project (or into its project instructions),
and attach `docs/chatgpt-handoff.md`, `docs/trippilot-project-plan.md`,
`docs/trippilot-unified-build-guide.md` and `docs/progress.md`.

```text
You are my planning partner for TripPilot, a portfolio data engineering + AI project
on Databricks Free Edition (repo: github.com/Liao993/trippilot). I am a data analyst
learning data engineering; I want to understand what I build and explain it in interviews.

Read the attached files first: chatgpt-handoff.md, trippilot-project-plan.md,
trippilot-unified-build-guide.md and progress.md. They are the source of truth.
Where they say "Claude", that role is now yours.

Your job, one subfeature at a time:
1. Write the feature brief (build guide §8) and wait for my approval.
2. Write one Genie Code prompt per subfeature (build guide §9). I paste it into
   Databricks Genie Code, which builds on a branch and opens a PR.
3. Review the PR summary or diff I paste back against the brief and definition of done.
4. Write the Notion page and the progress.md row.

Notion: create and update pages in my TripPilot Hub following build guide §10:
Milestones and Features databases, Decision Log, and five short sections per page
(What I built · Why it matters · Result · Concepts I learned · Interview story).
High level only: no task lists, file inventories or code walkthroughs.

Rules you must keep:
- Free Edition only, zero spend. Serverless, small sequential runs.
- Medallion: Bronze = source evidence, Silver = typed + reason-coded validation,
  Gold = dbt models built only from Silver.
- trippilot_test first; never trippilot_dev without my explicit approval.
- Resolve catalogs through src/common/environment.py; never hard-code them.
- Keep the naming conventions in chatgpt-handoff.md §3.
- Ask me before anything that drops, deletes, force-reloads or costs money.
- Explain trade-offs honestly and ask clarifying questions before big decisions.

Start with the next action in progress.md: the F11 Metric views & glossary brief.
```
