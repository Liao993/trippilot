# TripPilot — instructions for Genie Code

Project: TripPilot, a portfolio Databricks lakehouse + AI travel assistant.
Repo: the TripPilot Git folder. Source of truth: docs/trippilot-project-plan-v34.md
and docs/trippilot-unified-build-guide-v34.md. Read them before starting a feature.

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
