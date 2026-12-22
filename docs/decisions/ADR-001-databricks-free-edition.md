# ADR-001: Run everything on Databricks Free Edition

Status: Accepted, 2026-12-03 (recorded 2026-12-22)
Feature: F02 Databricks foundation (PR [#11](https://github.com/Liao993/trippilot/pull/11)), widened to the whole platform in plan v34 (PR [#44](https://github.com/Liao993/trippilot/pull/44))

## Context
TripPilot is a portfolio project with no budget. Until plan v33, Databricks held the data, while the metrics, search and LLM parts were planned as local tools.

## Decision
Use Databricks Free Edition for every layer: storage, processing, SQL, search, model and app. The project must never need a paid service. Search, model and app are planned and not built yet.

## Alternatives
- **Databricks for data, local tools for AI (MetricFlow, Chroma, Ollama, local Streamlit).** This was plan v33. Rejected because it means a second set of infrastructure to maintain and depends on local hardware.
- **dbt Cloud, paid APIs or paid hosting.** Rejected because the project must stay free.
- **Another data platform.** No comparison was recorded.

## Consequences
- Compute is serverless only and has a daily quota, so jobs stay small and run one after another.
- Outbound internet is restricted, so source files are downloaded elsewhere and uploaded.
- There is no uptime guarantee, and use must be personal and non-commercial.
- A commercial version, or a workload that no longer fits the quota, would make us change this.
