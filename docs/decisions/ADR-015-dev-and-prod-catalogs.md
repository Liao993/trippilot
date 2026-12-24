# ADR-015: Separate dev and prod by catalog and account, release through GitHub

Status: Accepted, 2026-12-23. Replaces [ADR-006](ADR-006-separate-test-catalog.md).
Feature: [F12 Pre-plan](https://app.notion.com/p/43f2e244540480dfb403e844e8b0a975)

## Context
Only code kept a test run away from the official data, and both catalogs looked almost the same.

## Decision
- `trippilot_dev` holds a small sample, written by `sp-dev` (coding agents). Until the first release is checked, the sandbox is still named `trippilot_test`.
- `trippilot_prod` holds all data, written only by `sp-prod`.
- GitHub Actions deploys the same job to production after the owner approves. The `sp-prod` secret is in the GitHub environment and nowhere else.

## Alternatives
- **Keep the guard in code.** Rejected: a bug or a changed setting could pass it.
- **Release from the owner's Mac.** Rejected: nothing forces a review, and the production login would sit on the machine agents work on.

## Consequences
An agent on the owner's Mac uses the owner's GitHub login. A hook blocks its approval command, but only the rule that the owner approves fully covers this.
