# TripPilot

A travel data platform on Databricks (PySpark up to Silver, dbt for Gold), built by its owner as a public portfolio project.

## Workflow
- Every feature goes through three skills: `feature-plan` in its own session until the owner approves the Pre-plan, then `feature-build`, one session per subfeature, until every build step is ticked. A fresh session writes the review page with `feature-review`. The owner says "done" to close it.
- A message that is only a link to a feature page or its Pre-plan means: use `feature-build`. It checks the approval and the ticks, and says when another skill is next.
- Build only from a Pre-plan page in Notion that the owner approved. No approval: stop and say so. It holds everything the build needs, so do not open the project plan.
- Before building, compare the plan with the code. Note small differences and go on. If a difference changes scope, architecture, security, cost or production setup, stop and ask.
- New branch, tests first, pull request. During a step, run only the tests for the changed code. Run `just check` once before each pull request. Merge it yourself when CI is green and the independent review has no open finding, unless that would release unfinished work. Never deploy to production.
- Keep command output short: quiet flags, only the lines or counts you need, long output to a file. When something fails, show the error, not the whole log.
- Finish one subfeature before the next one starts. Keep building after a merge until the subfeature is done, then hand over to a fresh session as `feature-build` says. Do the same when the owner has a step that takes more than an hour. End every message that stops with where to answer. Before a release approval, say in a few lines what will be deployed, and check the result of the run yourself. Otherwise stop only for a step or release approval that only the owner can give and nothing else can go on without, a missing approval, or a change to scope, architecture, security or production settings.
- On the page "Questions & notes", never touch the owner's section "Your questions". Before ticking a pull request, add its errors, decisions and surprises to "Claude's notes".
- Save tokens: one session per subfeature, search before reading, read a file or Notion page once, use a subagent only for the review, a wide search or a long log, and run no parallel agent teams, loops or extra worktrees. Up to three checks of a waiting release are fine.
- Say "it works" only after checking the diff and the test results. Link both.
- Important decisions go in docs/decisions/ as ADRs.
- If only the owner can do a step, stop and print the exact steps, where to do them, how to check them and how to resume. When the owner says it is done, check it, tick it in the build steps table and continue. The checkboxes under "Your actions" belong to the owner.
- Read Notion comments when the owner says in chat that a review round is ready. Answer all of them, and repeat until the owner approves. Never write an approval date on your own, only to record an approval the owner gave in chat.
- Never use the owner's admin login or a production login. Only the owner approves a release, so never approve one through the GitHub API or change a release environment.
- Never ask for a secret in chat, and never write one in Notion or in code.
- Feature pages: the owner's Notion feature database ("Epics")

## This project
- `just setup` creates the venv. `just dbt <args>` runs dbt against the sandbox.
- `trippilot_dev` is the sandbox and the only place to write. `trippilot_prod` holds the official data: no access, no changes.
- For Databricks use the CLI with `-p trippilot-dev`, the robot account `sp-dev`.
- The repo is public: no workspace address, IDs or secrets.
- `.claude/hooks/guard.py` blocks secret files, production commands, table drops, Databricks login and token commands, force pushes and pushes to `main`. Other agents, and cloud threads in a project where the hook may not run, follow the same rules without it.
- Design and decisions: `docs/architecture.md` and `docs/decisions/`.
