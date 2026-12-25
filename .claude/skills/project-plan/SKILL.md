---
name: "project-plan"
description: "Write or review the plan for a whole project in Notion, with the user's decisions at the top. Use when starting a project, choosing its tools and trade-offs, answering comments on its plan, or changing its scope, stack, cost or feature list. For one feature, use feature-plan."
---

# Project plan

A new project starts with one plan page in Notion, before any feature. This skill ends when the user says "confirmed". After that, each feature goes through three skills: `feature-plan`, `feature-build` and `feature-review`.

## Steps
1. **Learn the goal.** Read what exists: the user's messages, the repo, and earlier plans. Ask only what you cannot find out and what would change the plan. For a brand-new idea, brainstorm in chat first: the problem, who it is for, what the user wants to learn, the limits (time, money, tools), and two or three options with your recommendation. Write the page only after the user picks a direction.
2. **Choose the goal before the tools.** For each tool, say why it fits and what we give up. Check limits and prices online, since they change. Mark what is not tested yet, and name the fallback.
3. **Write the page** from the template below, in Notion. Remove the sections the project does not need. Keep the order, so every plan reads the same way.
4. **Put the decisions first.** One table at the top holds every open choice, about seven at most: your recommendation and what it gives up. There is no column for the user's answer, because the user comments on the recommendation.
5. **Review in rounds.** The user comments on the recommendations and says so in chat. Reply in each thread, update the table in the same round, start an agreed recommendation with "Agreed (date)", and list what changed below it, so the user reviews only that part. Start a new round only when a real decision is still open.
6. **Finish.** When the user says "confirmed", put the date at the top. Record the choices that are expensive to reverse as the first ADRs in the repo. Create feature pages one at a time, only when each feature starts.

## Rules
- Feature pages are created by `feature-plan`, built by `feature-build` (which opens, checks and merges its own pull requests) and reviewed by `feature-review`. A plan must not promise more manual steps than that needs. Every production release stays behind the user's approval.
- List the setup only the user can do once, for this project, in section 12: where it is done, and how to check it. Put it all first, so the agent can then work without waiting.
- The Notion page is the only master. Edit it in place and never start a second version. A public repo can hold a short version: goal, features and status. Do not link the plan from `AGENTS.md` or from feature pages, because an agent may open it and spend tokens on it.
- Nothing is built before "confirmed". A question or silence is not a confirmation.
- The project must outlive any one agent. Keep context, tools, checks, access and lessons in the repo or in Notion, not inside one agent.
- Never put secrets in Notion, chat or the repo. Say where to store them.
- Do not write an assumption as a fact. Say what you checked and what you did not.
- Answer a comment in its own thread, in about 6 lines or less. Do not resolve the user's threads unless they ask. The user resolves a thread when satisfied, and replies to keep it open. Resolving is not approval.
- After confirmation, a change to scope, stack or cost goes on this page: highlight it, mark it "Updated (date)", and add one change log line. Changes to one feature go on its own pages.

## Template
Text in *italics* is a note for the writer. Remove it from the finished page.

# [Project name]: project plan

> **Status:** draft, round [N], [DATE]. Read "Decisions for you" first. Nothing is built before you say "confirmed".

## Decisions for you

*Always at the top. Only real choices, at most about seven. The agent recommends one option for each. When a row is agreed, keep it as a record and change the plan below to match.*

| # | Decision | Recommendation | Why, and what we give up |
| --- | --- | --- | --- |
| D1 | | | |

*From round 2 on, add "What changed since you last read this" here, in a few lines.*

## 1. Goal and scope

| Field | Plan |
| --- | --- |
| Goal | *One sentence: who can do what when this is finished* |
| Users | |
| Data or inputs | *Source, size, licence, how often it changes* |
| Skills to practise | |
| Budget | *The amount, and what stops us at the limit* |
| Out of scope | *What a reader might expect but will not get* |

## 2. Features

*One numbered list, in build order. Put a thin version of the whole product early, so problems with login, permissions and limits show up before the large parts are built. S is one pull request, M is two or three, L is four or more.*

| ID | Feature | Result for the user | Size | Status |
| --- | --- | --- | --- | --- |
| F01 | Project setup | The project runs locally, the checks pass in CI, and the template is tailored to this plan: rules in `AGENTS.md`, blocked actions, check command and agent plugins | | Next |

## 3. Architecture

*One diagram and a few lines on how the parts connect.*

## 4. Tools and trade-offs

*Choose the goal first, then the tool. Mark anything that is not tested yet, and name the fallback.*

| Layer | Tool | Why | What we give up | Tested? |
| --- | --- | --- | --- | --- |
| | | | | |

## 5. Foundation that outlives the agent

*The project should keep working when you switch from one coding agent to another. Each layer lives in the repo or in Notion, not inside one agent.*

| Layer | Question it answers | In this project |
| --- | --- | --- |
| Context | How does a new agent learn the project? | This plan and the Pre-plans in Notion. `AGENTS.md`, `docs/architecture.md` and `docs/decisions/` in the repo |
| Tools | Which commands does every agent use? | *Command line tools with fixed versions, and one name for each task, for example `just check`* |
| Verification | How do we know a change is good? | *Style checks, tests, CI on every pull request* |
| Runtime | Where does the agent run, and as whom? | *Local or cloud, which account, which sandbox* |
| Experience | Where do lessons go? | Review & Learning pages in Notion, ADRs, and changes to the workflow skill |

*Files for one agent only, such as `.claude/settings.json`, should be thin. They point to the shared rules or enforce them.*

## 6. Environments and releases

| | Dev | Prod |
| --- | --- | --- |
| Purpose | Build and test | The real result |
| Data | *Small fixed sample* | *Full data* |
| Written by | *The agent, through its own limited account* | *Only the release job, after you approve* |
| Can the agent read it? | Yes | No |

**How a change reaches prod:** *branch, pull request, CI, merge, your approval, release, check after the release.*

**Way back:** *how to return to the previous version.*

## 7. Agent access and secrets

| Level | Actions |
| --- | --- |
| Allowed | *Edit on a branch, run the check command, open pull requests, use the dev sandbox* |
| Only after you say yes | *New dependencies, anything that costs money or quota, changes to this plan* |
| Blocked by settings, not only by instructions | *Secret files, production, deleting data, pushing to `main`* |

*Say where each secret is stored and who can use it. Never write a secret in Notion, in chat or in the repo. Prefer a login without a stored secret where the platform offers one.*

## 8. Testing

**Rule:** a test must protect data or a decision. If nobody would act when it fails, delete it.

| Level | What it checks | Data | Where and when |
| --- | --- | --- | --- |
| Unit | | *A few invented rows* | *Local and CI, every pull request* |
| Integration | | *The dev sample* | *Dev, when the pipeline changes* |
| Release | | *Prod, read-only* | *After each release* |
| AI, if the project has any | *Right answer, right source, right refusal* | *Fixed questions, some kept hidden* | *Before each release that changes the AI part* |

## 9. Features in detail

*A few lines each. The Pre-plan adds the rest when the feature starts.*

### F01 [Name]

- **Goal:**
- **What we build:**
- **Done when:** *something you can check*
- **Your actions:** *only what a person must do*
- **You learn:**

## 10. Success criteria

*Three to six measurable targets for the whole project.*

## 11. Limits, risks and open checks

*Say what has not been tested yet. Do not write an assumption as a fact.*

| Limit or risk | What we do |
| --- | --- |
| | |

## 12. Next steps and your actions

- [ ] Answer the decisions at the top
- [ ] Say "confirmed"

**Set up once, before the first feature.** *Keep the rows this project needs.*

| Setup | Where | How to check |
| --- | --- | --- |
| Protect `main`: pull request and green CI required | *GitHub, repository settings, Rules* | *A direct push is refused* |
| Release needs your approval | *GitHub, repository settings, Environments* | *A release run waits for you* |
| Sandbox login for the agent, never a production one | *The platform, then the cloud environment's variables* | *The agent reads the sandbox and is refused production* |
| Turn off connectors and plugins this project does not use | *claude.ai settings* | */usage shows less spent on tools* |

## 13. Change log

*One line per change after the plan is confirmed. Notion's page history keeps the earlier drafts.*

| Date | What changed | Why |
| --- | --- | --- |
