# ADR-009: Describe tables and quality rules in YAML contracts

Status: Accepted, 2026-11-13 (recorded 2026-12-22)
Feature: F03.2 Validation (PR [#14](https://github.com/Liao993/trippilot/pull/14)) and F04.1 (PR [#16](https://github.com/Liao993/trippilot/pull/16)), used by every Bronze and Silver table since

## Context
Column lists, types and quality rules change for different reasons than code does. When they sit inside notebooks they are hard to review and easy to repeat.

## Decision
- Each Bronze, Silver and tracking table has a YAML file in `contracts/` with its columns, key and rules.
- The Silver code reads the contract and builds its output from it.
- CI checks every contract. Gold uses dbt's own YAML files for the same purpose.

## Alternatives
- **Write the rules in the Python code.** Rejected so that rules can be reviewed and changed separately from the logic.
- **An existing data quality tool.** No comparison was recorded.

## Consequences
- A rule change is a small, readable diff.
- Each Silver rule carries its reason, measured on the real data.
- We maintain our own checker. `src/quality/config_validation.py` is 1,125 lines long.
- The CI checks test the YAML files, not the data. If the cost keeps growing, dbt tests or a standard tool should be compared.
