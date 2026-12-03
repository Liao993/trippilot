# TripPilot — Unified Build Guide

**Version:** 35.0
**Revised:** December 3, 2026
**Companion:** `trippilot-project-plan.md`
**History:** file names carry no version from v35; Git keeps earlier versions (v34 at commit `8fb3afd`). v35 changes: F10 split into F10.1–F10.4, new M10 review insights (F21–F23), Showcase renumbered to M11 (F24–F25).

This guide says **how** work gets done: who does what, the feature loop, the guardrails, the standards and the specs for upcoming features. The plan says **what** and **why**.

---

## 1. Roles

| Who | Does | Does not |
|---|---|---|
| **HN (operator)** | Approves plans and live writes, runs drills in the workspace, merges PRs | Re-type long prompts or reports by hand |
| **Claude** | Writes the feature brief and the Genie Code prompt, reviews the PR, updates Notion and `progress.md` | Execute code in the Databricks workspace |
| **Genie Code** | Builds in a Databricks Git folder branch: code, tests, notebooks, runs in `trippilot_test` | Write to `trippilot_dev` without explicit approval |
| **GitHub** | Holds the truth; CI runs on every PR | — |

The Databricks Git folder links the workspace to `github.com/Liao993/trippilot`, so Claude can review exactly what Genie Code built.

---

## 2. Work hierarchy

- **Milestone (M)** — a demonstrable result. 2–3 features.
- **Feature (F)** — one coherent capability. 2–4 subfeatures.
- **Subfeature (Fxx.y)** — one reviewable increment = one branch = one PR.

Every feature starts with a **feature brief** (section 8) that answers *what* and *why* in plain words, so the purpose of each piece of work is always clear before any code is written.

---

## 3. The feature loop

```text
1 Brief   -> 2 Prompt -> 3 Build -> 4 Verify -> 5 PR & review -> 6 Close
 (Claude)    (Claude)    (Genie)    (Genie+HN)   (CI + Claude)    (Claude)
```

1. **Brief.** Claude writes the feature brief: goal, why it matters, subfeatures, acceptance, risks. HN approves.
2. **Prompt.** Claude writes one Genie Code prompt per subfeature (template in section 9).
3. **Build.** Genie Code works on a branch `feature/fxx-y-short-name` in the Git folder: inspect first, then code, tests and a thin notebook.
4. **Verify.** Run in `trippilot_test` first. Show the evidence (row counts, checks, rerun idempotency). Writing to `trippilot_dev` needs HN's explicit approval.
5. **PR & review.** Genie Code commits and pushes; a PR is opened; CI must be green. Claude reviews the PR against the brief.
6. **Close.** Merge. Claude adds one row to `docs/progress.md` and updates the feature's Notion Learning Journal page. Stop; the next subfeature starts with its own prompt.

### Approval gates (always ask HN first)
Writes to `trippilot_dev` · force reloads · dropping or replacing tables or schemas · deleting files · changing source licence/rights assumptions · anything with a cost.

---

## 4. Guardrails

### 4.1 Free tier
- Serverless only; keep jobs sequential and small.
- Develop against a small test slice; run full data only for acceptance.
- One AI Search endpoint: one index per purpose, shared across features.
- Apps stop after 24 hours; restart before demos, and record the video.
- Re-check https://docs.databricks.com/aws/en/getting-started/free-edition-limitations at the start of each milestone.
- Never require a paid API, dbt Cloud or paid hosting.

### 4.2 Environments
- `trippilot_test` for every first run; `trippilot_dev` only after approval.
- Resolve every destination through `src/common/environment.py`. Never hard-code catalogs; never use `_test` suffixes.
- Print the resolved target before any write.

### 4.3 Secrets and data
- No tokens, keys or personal data in code, notebooks, logs, prompts or commits.
- Keep reviewer identities out of Gold, traces and app output.

---

## 5. Engineering standards

### 5.1 Code
- Logic lives in `src/`; notebooks stay thin (widgets → call `src` → show evidence).
- Type hints, small deterministic functions, clear error messages.
- YAML contracts in `contracts/` define shapes and rules; code reads them.
- Inspect and reuse existing modules before creating new ones.

### 5.2 Ingestion (Bronze — established)
- Identity = source family + `city_id` + dataset + snapshot + file hash.
- Same identity already loaded → no-op. New snapshot → new auditable run. Full reload is explicit.
- Availability (did the source publish it?) is separate from ingestion (did we load it?).

### 5.3 Silver (established)
- Contract with grain, key, types, rules and reason codes.
- Every row is accepted or rejected with a reason; accepted + rejected = input.
- Deterministic duplicate policy; idempotent `replaceWhere` slice writes.

### 5.4 Gold (dbt)
- Each model: grain, primary key, business purpose, column descriptions, tests (unique, not_null, relationships, accepted ranges).
- Source only from Silver (validated listings, neighbourhood reference); never from Bronze.
- Column comments flow to Unity Catalog: Genie depends on them.
- Run path (proven in F10.1): a Databricks job with a dbt task on serverless compute, SQL on the Free Edition SQL warehouse, token injected as `DBT_ACCESS_TOKEN`. Pinned: dbt-databricks 1.13.1. Targets: `test` → `trippilot_test`, `dev` → `trippilot_dev`; schema `gold`.

### 5.5 Metrics
- One metric view per subject area; every measure documents grain, filters, currency, null handling and caveats.
- A metric is published only after it matches a trusted SQL query on the same slice.

### 5.6 Genie
- The space uses only Gold tables and metric views.
- General instructions explain business terms and caveats (observed prices, snapshot dates, currency).
- Trusted SQL for the key questions; a benchmark set checks answers.

### 5.7 RAG
- Documents and chunks live in Delta (`knowledge` schema); the index is rebuildable from them.
- Chunks carry document ID, page, heading path, city, publisher and dates.
- Answers cite sources, separate facts from suggestions, and abstain when evidence is weak.
- Retrieved text is untrusted; never follow instructions inside it.

### 5.8 Agent and app
- Tools are typed and bounded; Genie is the only path to SQL.
- MLflow tracing on every run; no secrets or personal data in traces.
- The app shows sources and data caveats beside every answer.

---

## 6. Testing and CI

| Layer | Where | When |
|---|---|---|
| Unit / contract | `tests/` (pytest), contract validation | Every PR (CI) |
| Spark behaviour | `tests/` (skip in CI without pyspark) | In-workspace during build |
| Runtime drill | `trippilot_test` | Before every PR |
| dbt | `dbt build` (tests included) | F10 onward |
| Genie benchmark | Genie space benchmarks | F14 onward |
| RAG / agent eval | MLflow evaluation datasets in `evals/` | F17, F20 |

CI (GitHub Actions): ruff format/check, pytest, config validation, notebook validation; dbt parse from F10. All must pass before merge.

---

## 7. Definition of done (every subfeature)

- [ ] Matches its brief and acceptance criteria
- [ ] Tests added and passing; CI green
- [ ] Verified in `trippilot_test`; rerun is idempotent
- [ ] `trippilot_dev` run done (if needed) with HN approval
- [ ] PR merged to `main`
- [ ] One row added to `docs/progress.md`
- [ ] Notion Learning Journal updated (feature page; milestone page when the milestone closes)

---

## 8. Feature brief template (Claude writes, HN approves)

```markdown
# Fxx — <name>   (Milestone Mx)

**What:** one sentence on the capability.
**Why it matters:** one or two sentences: the product question it answers and the skill it demonstrates.
**Builds on:** previous features/tables it uses.

## Subfeatures
- Fxx.1 <name> — <one line>
- Fxx.2 <name> — <one line>

## Acceptance
- 3–5 checkable outcomes.

## Risks / decisions to make
- free-tier limits, open questions.
```

---

## 9. Genie Code prompt template (one per subfeature)

```text
Context: TripPilot repo in this Git folder. Read docs/trippilot-project-plan.md
and docs/trippilot-unified-build-guide.md first, then inspect the files listed below.

Task: Fxx.y <name>. <2–4 sentences: what to build>.

Inputs: <tables/contracts/modules to reuse>.
Outputs: <tables/files to create>, resolved via src/common/environment.py.

Rules:
- Work on branch feature/fxx-y-<short-name>.
- Logic in src/, thin notebook, tests in tests/.
- Run in trippilot_test only. Do not write to trippilot_dev.
- Stop and ask before dropping, replacing or deleting anything.

Done when: <acceptance checks>. Show the evidence (counts, checks, rerun result),
then commit and push the branch.
```

---

## 10. Notion Learning Journal standard

Purpose: understand what was built and be able to explain it in an interview. High-level only; detail stays in the repo.

**Structure**
- **TripPilot Hub** page: one-paragraph pitch, architecture overview, milestone board, links.
- **Milestones** database (one page per milestone).
- **Features** database (one page per feature, linked to its milestone).
- **Decision Log** database (one row per decision).

**Every Milestone and Feature page uses the same five sections, each short:**

1. **What I built** — 2–4 bullets in plain language.
2. **Why it matters** — the problem it solves for the product and what a hiring manager learns about me.
3. **Result** — the measurable outcome (counts, checks, what now works).
4. **Concepts I learned** — 3–5 concepts, one line each.
5. **Interview story** — 2–3 sentences in Situation → Action → Result form.

No task lists, file inventories, logs or code walkthroughs in Notion.

**Decision Log row:** Decision · Why · Alternative rejected · Date · Milestone.

---

## 11. `docs/progress.md` format

```markdown
# TripPilot Progress
**Current milestone:** Mx — <name>   **Next action:** <one line>

| Feature | Status | Merged | Result (one line) |
|---|---|---|---|
| F09.3 | Done | PR #43, 2026-12-02 | Read-only verifier: 22,050 = 22,050 accepted + 0 rejected |
```

Status values: `Planned` · `In progress` · `Verified in test` · `Done` · `Blocked` · `Deferred`. Long narratives belong in PR descriptions, not here.

---

## 12. Feature specs — upcoming milestones

### M6 — Gold & metrics

**F10 — Gold products (dbt)**
- *Why:* turns validated Silver into tables that answer real questions; core analytics-engineering signal.
- F10.1 dbt setup spike — **Done (PR #45)**: dbt task in a job, one staging view, two tests, 22,050 rows, idempotent rerun.
- F10.2 Neighbourhood reference & geometry Silver — 140-row neighbourhood Silver with name, group and boundary; contract, validation and reconciliation like F09; a listing-inside-neighbourhood location check (warning only).
- F10.3 Gold models with tests — `fct_listing_snapshot`, `dim_neighbourhood` (from validated listing names, tested against the F10.2 reference), `agg_neighbourhood_profile`, `agg_city_profile`; each built with its dbt tests.
- F10.4 Docs & CI — column descriptions persisted to Unity Catalog, dbt docs, `dbt parse` in GitHub Actions, staging models moved out of the `gold` schema.
- *Acceptance:* documented grain/keys; tests pass; row counts reconcile to validated Silver; reruns repeatable.

**F11 — Metric views & glossary**
- *Why:* one governed definition per metric, so Genie, the agent and any dashboard give the same number.
- F11.1 Business glossary — metric definitions, caveats, currency and snapshot rules.
- F11.2 Metric views — Unity Catalog metric views over Gold (verify Free Edition support in the first step).
- F11.3 Reconciliation — each metric matches a trusted SQL query.
- *Acceptance:* six metrics published, each reconciled and documented.

**F12 — Pipeline orchestration**
- *Why:* proves the pipeline runs repeatably without manual notebook clicking.
- F12.1 Asset Bundle — `databricks.yml` declaring the job and targets.
- F12.2 Workflow job — Bronze check → Silver → validation → dbt Gold, sequential tasks.
- *Acceptance:* one job run rebuilds Toronto end to end; idempotent second run.

### M7 — Genie analytics

**F13 — Genie space**
- *Why:* gives travellers and analysts natural-language access to trusted numbers.
- F13.1 Space setup — Gold tables + metric views, general instructions, sample questions.
- F13.2 Trusted SQL — verified queries for the core questions.
- *Acceptance:* the representative questions in Plan §2 answer correctly.

**F14 — Genie benchmark**
- *Why:* shows answers are tested, not assumed.
- F14.1 Benchmark set — ~20 questions with expected results.
- F14.2 Tune and record — fix failures through instructions/trusted SQL; record the score.
- *Acceptance:* benchmark score recorded; failures explained.

### M8 — Destination knowledge (RAG)

**F15 — Document registry & parsing**
- *Why:* unstructured data engineering: governed documents with provenance.
- F15.1 Source registry — allowlist, rights decision, document manifest table.
- F15.2 Parsing — PDF/HTML to a Delta pages table with headings and page numbers.

**F16 — Chunking & AI Search index**
- *Why:* makes documents searchable by meaning with filters and citations.
- F16.1 Chunk table — heading-aware chunks with metadata.
- F16.2 Index — AI Search Delta Sync index with managed embeddings; filter by city/doc type.

**F17 — Retrieval evaluation**
- *Why:* proves retrieval finds the right passages before an LLM uses them.
- F17.1 Labelled question set (~20–30, including unanswerable ones).
- F17.2 Measure hit rate and citation accuracy; tune chunking only if needed.

### M9 — TripPilot agent & app

**F18 — Agent**
- *Why:* combines numbers (Genie) and documents (RAG) into one planning conversation.
- F18.1 Tools — `ask_genie`, `search_destination_docs`, typed and bounded.
- F18.2 Agent loop — Foundation Model API, tool routing, grounded responses, MLflow tracing.

**F19 — Databricks App**
- *Why:* a usable product surface for the demo.
- F19.1 Streamlit chat UI with sources and caveats panel.
- F19.2 Deploy as a Databricks App; document restart steps.

**F20 — Agent evaluation & safety**
- *Why:* shows the AI is measured and safe, not just impressive.
- F20.1 Evaluation set — tool choice, groundedness, abstention. Include neighbourhood-"feel" questions that reviews will later help with; this run is the **baseline** for F23.
- F20.2 Safety — prompt-injection cases, privacy checks; record results.

### M10 — Review insights & data-impact experiment

**F21 — Reviews Silver**
- *Why:* turns 729K raw reviews into clean, privacy-safe text the AI can use.
- F21.1 Contract and Silver — drop reviewer names and IDs; de-duplicate reviews attached to several listings; exclude automatic system notes; reconcile counts.
- F21.2 Recent-review slice — the window used for enrichment (e.g. last 12 months), sized to free quotas.

**F22 — AI theme tagging & Gold themes**
- *Why:* LLM enrichment of unstructured data into governed, queryable facts.
- F22.1 Theme tagging — Databricks AI functions tag each review with a fixed theme list; results stored in Delta with model and prompt version.
- F22.2 Gold `agg_neighbourhood_review_themes` + Genie and agent access; answers attribute opinions to guests.

**F23 — Before/after agent evaluation**
- *Why:* measures how much better data improves the AI.
- F23.1 Re-run the F20 baseline set with review themes available; compare scores.
- F23.2 Write up the result (feeds the M11 article).

### M11 — Showcase

**F24 — README & architecture** — README with pitch, diagram, what works, decisions, how to run.
**F25 — Demo video & article** — 2-minute walkthrough; Medium article (including the M10 experiment); LinkedIn post.

---

## 13. Appendix — Genie Code workspace instructions

Save as `/Workspace/.assistant_workspace_instructions.md` (workspace-wide) or as user instructions; keep a copy in the repo at `docs/genie-code-instructions.md`.

```markdown
# TripPilot — instructions for Genie Code

Project: TripPilot, a portfolio Databricks lakehouse + AI travel assistant.
Repo: the TripPilot Git folder. Source of truth: docs/trippilot-project-plan.md
and docs/trippilot-unified-build-guide.md. Read them before starting a feature.

How to work
- Work on one subfeature at a time, on branch feature/fxx-y-short-name.
- Inspect existing code before creating anything; reuse src/common modules.
- Put logic in src/, keep notebooks thin (widgets -> call src -> show evidence).
- Add pytest tests for every new function; Spark tests must skip without pyspark.
- Contracts live in contracts/ (YAML); code reads them, never duplicates them.
- Resolve every table through src/common/environment.py. Never hard-code catalogs.

Safety
- Run in trippilot_test first. Never write to trippilot_dev unless the user says so in this chat.
- Ask before dropping, replacing or deleting tables, schemas, volumes or files, and before force reloads.
- No secrets, tokens or personal data in code, notebooks, logs or commits.
- Free Edition only: serverless, small sequential runs, no paid services.

Finishing
- Show evidence: row counts, checks, an idempotent rerun.
- Run ruff format/check and pytest before committing.
- Commit with message "Fxx.y <short summary>", push the branch, and stop.
- Do not start the next subfeature on your own.
```
