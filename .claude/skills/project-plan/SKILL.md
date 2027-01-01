---
name: "project-plan"
description: "Write or review the plan for a whole project in Notion, with the user's decisions at the top. Use when starting a project, choosing its tools and trade-offs, answering comments on its plan, or changing its scope, stack, cost or feature list. For one feature, use feature-plan."
---

# Project plan

A new project starts with one plan page in Notion, before any feature. This skill ends when the user says "confirmed". After that, each feature goes through `feature-plan`, `feature-build` and `feature-review`.

## Steps
1. **Learn the goal.** Read what exists: the user's messages, the repo, and earlier plans. Ask only what you cannot find out and what would change the plan. For a brand-new idea, brainstorm in chat first: the problem, who it is for, what the user wants to learn, the limits (time, money, tools), and two or three options with your recommendation. Write the page only after the user picks a direction.
2. **Choose the goal before the tools.** For each tool, say why it fits and what we give up. Check limits and prices online, since they change. Mark what is not tested yet, and name the fallback.
3. **Write the page** from the template below. Remove the sections the project does not need, and keep the order.
4. **Put the decisions first.** One table at the top holds every open choice, about seven at most: your recommendation and what it gives up. There is no column for the user's answer, because the user comments on the recommendation. An agreed one starts with "Agreed (date)".
5. **Review in rounds,** as in "Comments in rounds". Start a new round only when a real decision is still open.
6. **Finish.** When the user says "confirmed", make the final version and put the date at the top. Record the choices that are expensive to reverse as the first ADRs in the repo. Then create a short page for every feature in one go, as in "Start" of `feature-plan`.

## Comments in rounds
*The same text is in `project-plan`, `feature-plan` and `feature-review`. It applies to every Notion page the user reads, Implementation too. "Chat" is the project chat, a thread or the terminal.*

1. **Start.** The user comments on the whole page, then writes "check the plan" or "check F2" in chat. Notion does not notify the agent. Don't answer earlier, while the user is still typing.
2. **Answer each comment in its own thread,** in about 6 lines or less, with a small example. If it needs more, change the page and point to it. Disagree when you have a reason. If the comment only asked for an edit, start with "Done:", so the user can close it without reading on. Never add a section with answers to the page.
3. **Change the page in the same round,** in every place the answer affects, and keep the rest of the layout. A question that only asks to understand changes nothing, unless the page was wrong or unclear, or the answer matters for a later build.
4. **Keep threads attached.** Reply first, then make small edits in place. Replacing a commented block or table row cuts its thread loose. If that happens, post the answer again as a new comment on the new text.
5. **Show what changed.** Mark it yellow, remove the yellow of the round before, and add one change log line if the page has a log. If most of the page is new, say so in chat and mark only what the user must decide.
6. **Write what matters for the build into the page,** because nobody reads old comments later: open if the user should know it, else in the closed agent toggle. In a project plan that is "Notes for the Feature plans", one line per feature.
7. **Closing a thread.** The user resolves it, which means "I understand" and is not an approval. A reply keeps it open. The agent resolves the "Done:" ones itself if its connection can (Notion plans below Business can't).
8. **Final version.** When the user approves or asks for the final version, don't start another round, even if threads are open. Answer them, mark open recommendations as agreed, remove all yellow, and resolve the threads or send their links. Ask first only if a comment would change the scope, the cost or a decision.

**Where to ask.** The user asks in chat when a step blocks them, and gets the answer there right away. Everything else goes in comments. The agent's questions go on the page too, complete enough to decide, because the user may have only a phone for chat. Chat gets one or two lines with the link: what changed and what to read next. A yes or no in a comment counts once the user writes "check F2" in chat.

**Next step** only after the user's own words in chat: "confirmed", "approve F2", "2.1 done" or "done". Silence, a question or a resolved comment is not a yes. The newest answer wins.

## Rules
- **Show what the user should read, and close what only an agent needs,** in a toggle titled "For the agent (you can skip this)". Drop what neither of them needs.
- **Say each thing once.** The plan says what is built, why, and in which order, and the feature table is all it says about a feature. How it is built goes on the feature page.
- **Keep features small.** One feature has one topic, two or three subfeatures, and fits the time the user has in about a week. Split it when its parts are not connected. Each one ends with a release.
- **Few manual steps.** The agent merges its own pull requests, and every production release waits for the user's approval. List the setup only the user can do in section 12, all before the first feature: where it is done, and how to check it.
- **One master.** Edit the Notion page in place and never start a second version. A public repo can hold a short version: goal, features and status. Do not link the plan from `AGENTS.md` or from feature pages, because an agent may open it and spend tokens on it.
- **After confirmation,** a change to scope, stack or cost goes on this page: yellow, "Updated (date)", and one change log line. The user's yes in chat is enough, also during a build. Changes to one feature go on its own pages.
- **Be honest and safe.** Do not write an assumption as a fact: say what you checked and what you did not. Never put secrets in Notion, chat or the repo; say where to store them.

## Template
Text in *italics* is a note for the writer. Remove it from the finished page.

# [Project name]: project plan

> **Status:** draft, round [N], [DATE]. Read "Decisions for you" first. Nothing is built before you say "confirmed".

## Decisions for you

*Keep an agreed row as a record, and change the plan below to match.*

| # | Decision | Recommendation | Why, and what we give up |
| --- | --- | --- | --- |
| D1 | | | |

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

*One table, in build order. Put a thin version of the whole product early, so problems with login, permissions and limits show up before the large parts are built.*

| Feature and subfeatures | What works afterwards | Done when | Your part |
| --- | --- | --- | --- |
| **F1 Project setup**: 1.1 Name, 1.2 Name | The project runs locally, the checks pass in CI, and the template is tailored to this plan: rules in `AGENTS.md`, blocked actions, check command and agent plugins | *Something you can check* | *Only what a person must do* |

*Then two lines: after which feature there is something to show, and what to cut first if time gets short.*

## 3. Architecture

*One diagram and a few lines on how the parts connect.*

## 4. Tools and trade-offs

| Layer | Tool | Why | What we give up | Tested? |
| --- | --- | --- | --- | --- |
| | | | | |

## 5. How we work

| Step | Who | Finished when |
| --- | --- | --- |
| 1. Confirm this plan | You | You write "confirmed" |
| 2. Short pages for all features | Agent | You have read them |
| 3. Full Feature plan, just before its build | Agent | You write "approve F1" |
| 4. Build one subfeature at a time | Agent | You have read its files and write "1.1 done" |
| 5. Review & Learning | Agent, then you | You write "done" |

### How we talk

| You | The agent |
| --- | --- |
| Comment in Notion, then write "check the plan" or "check F1" in chat | Answers each comment in its own thread, changes the page, marks the changes in yellow, and writes what matters for building into the page |
| Resolve a comment when you understand the answer, or reply to ask more | Starts with "Done:" when the comment only asked for an edit, so you can close it right away |
| Ask in chat when a step blocks you. Ask in comments when you want to understand something | Answers in chat right away. Answers all comments of a page in one round |
| Say yes or no when something new comes up during a build: in a Notion comment, then "check F1" in chat | Asks under "Waiting for you" in Notion and sends only the link in chat. After your yes it updates this plan and the feature pages itself |
| Write "confirmed", "approve F1", "1.1 done" or "done" | Goes to the next step. Nothing else counts as a yes |

*Put sections 6 to 9 in one closed toggle titled "For the agent (you can skip this)". End it with "Notes for the Feature plans": one line per feature with what came up in the comments and matters for its build.*

## 6. Foundation that outlives the agent

*The project should keep working when you switch from one coding agent to another. Each layer lives in the repo or in Notion, not inside one agent.*

| Layer | Question it answers | In this project |
| --- | --- | --- |
| Context | How does a new agent learn the project? | This plan and the Feature plans in Notion. `AGENTS.md`, `docs/architecture.md` and `docs/decisions/` in the repo |
| Tools | Which commands does every agent use? | *Command line tools with fixed versions, and one name for each task, for example `just check`* |
| Verification | How do we know a change is good? | *Style checks, tests, CI on every pull request* |
| Runtime | Where does the agent run, and as whom? | *Local or cloud, which account, which sandbox* |
| Experience | Where do lessons go? | Review & Learning pages in Notion, ADRs, and changes to the workflow skill |

*Files for one agent only, such as `.claude/settings.json`, should be thin. They point to the shared rules or enforce them.*

## 7. Environments and releases

| | Dev | Prod |
| --- | --- | --- |
| Purpose | Build and test | The real result |
| Data | *Small fixed sample* | *Full data* |
| Written by | *The agent, through its own limited account* | *Only the release job, after you approve* |
| Can the agent read it? | Yes | No |

**How a change reaches prod:** *branch, pull request, CI, merge, your approval, release, check after the release.*

**Way back:** *how to return to the previous version.*

## 8. Agent access and secrets

| Level | Actions |
| --- | --- |
| Allowed | *Edit on a branch, run the check command, open pull requests, use the dev sandbox* |
| Only after you say yes | *New dependencies, anything that costs money or quota, changes to this plan* |
| Blocked by settings, not only by instructions | *Secret files, production, deleting data, pushing to `main`* |

*Say where each secret is stored and who can use it. Never write a secret in Notion, in chat or in the repo. Prefer a login without a stored secret where the platform offers one.*

## 9. Testing

**Rule:** a test must protect data or a decision. If nobody would act when it fails, delete it.

| Level | What it checks | Data | Where and when |
| --- | --- | --- | --- |
| Unit | | *A few invented rows* | *Local and CI, every pull request* |
| Integration | | *The dev sample* | *Dev, when the pipeline changes* |
| Release | | *Prod, read-only* | *After each release* |
| AI, if the project has any | *Right answer, right source, right refusal* | *Fixed questions, some kept hidden* | *Before each release that changes the AI part* |

## 10. Success criteria

*Three to six measurable targets for the whole project.*

## 11. Limits, risks and open checks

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

*One line per review round, and one per change after the plan is confirmed. Notion's page history keeps the earlier drafts.*

| Date | What changed | Why |
| --- | --- | --- |
