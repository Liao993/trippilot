# ADR-012: Coding agents use a sandbox robot account through the Databricks CLI

Status: Accepted, 2026-12-23
Feature: F11 Cleanup and local setup

## Context
The project is now built and tested on the owner's Mac by coding agents. They need to reach Databricks without being able to change the official data.

## Decision
- A service principal, `sp-dev`, can read and write `trippilot_test` only. It has no access to `trippilot_dev`.
- Its OAuth login lives only in `~/.databrickscfg`. Agents use the Databricks CLI and dbt with that profile.
- `just dbt` (`src/common/dbt_run.py`) reads the profile through the Databricks SDK when dbt starts and passes it on as environment variables. Nothing is printed or written.
- No workspace address, ID or secret is in the repo.

## Alternatives
- **The owner's login or a personal token.** Rejected because both carry admin rights.
- **A Databricks MCP connector.** Rejected because in practice it would need the admin login.
- **A second copy of the secret in a `.env` file.** Rejected so the secret stays in one place.

## Consequences
- A mistake by an agent stays in a sandbox that can be rebuilt.
- The secret expires after at most 365 days and has to be replaced.
- This replaces the run path in ADR-002: dbt now runs from the Mac. The old Databricks dbt job no longer gets the address it needs.
