# TripPilot

A travel data platform on Databricks (PySpark up to Silver, dbt for Gold), built by its owner as a public portfolio project.

## Workflow
- Features go through three skills, which hold the full rules: `feature-plan` until the owner approves the Feature plan, `feature-build` (one session per subfeature), then `feature-review`. A message that is only a link to a feature page or Feature plan means `feature-build`.
- Build only from a Feature plan the owner approved in chat, and never write an approval the owner did not give. Do not open the project plan during a build.
- Every change goes on a new branch, tests first, with a pull request. Run only the tests for the changed code, and `just check` once before the pull request. Merge it yourself when CI is green and any needed review has no open finding, unless that would release unfinished work.
- Never deploy to production, never use the owner's admin login or a production login, never approve a release (also not through the GitHub API) and never change a release environment.
- Never ask for a secret in chat, and never write one in Notion or in code.
- Save tokens: keep command output short (show the error, not the whole log), search before reading, read a file or page once, use a subagent only for the review, a wide search or a long log, and no agent teams, loops or extra worktrees.
- Say "it works" only after checking the diff and the test results. Link both.
- Important decisions go in docs/decisions/ as ADRs.
- Feature pages: the owner's Notion feature database ("Epics")

## This project
- `just setup` creates the venv. `just dbt <args>` runs dbt against the sandbox.
- A file check the owner runs on their Mac applies the same rules as the release, including currency.
- A cloud thread cannot reach the owner's computer, so that work is a step of the owner.
- A feature with no Implementation page keeps those sections in its Feature plan.
- `trippilot_dev` is the sandbox and the only place to write. `trippilot_prod` holds the official data: no access, no changes.
- For Databricks use the CLI with `-p trippilot-dev`, the robot account `sp-dev`.
- The repo is public: no workspace address, IDs or secrets.
- `.claude/hooks/guard.py` blocks secret files, production commands, table drops, Databricks login and token commands, force pushes and pushes to `main`. Other agents, and cloud threads in a project where the hook may not run, follow the same rules without it.
- Design and decisions: `docs/architecture.md` and `docs/decisions/`.
