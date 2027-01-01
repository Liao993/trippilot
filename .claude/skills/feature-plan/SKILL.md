---
name: "feature-plan"
description: "Plan one feature in Notion before any code: research and Feature plan. Use when starting a feature, writing or changing its Feature plan, answering comments on the plan (\"check F2\"), recording an approval (\"approve F2\"), or changing this workflow. To build an approved plan, use feature-build. For a whole project, use project-plan."
---

# Feature plan

First of three skills for one feature: **`feature-plan`**, `feature-build`, `feature-review`. It ends when the user approves the Feature plan in chat. It never writes code.

## Which skill now
Take the first row that fits, and load that skill if it is not this one.

| State of the feature | Skill |
| --- | --- |
| No Feature plan, no approval in its top line, or comments on the plan | `feature-plan` |
| Approved, and a build step is still ⬜, also a step of the user | `feature-build` |
| Every build step ✅ and the last subfeature is "done", or comments on the Review & Learning page | `feature-review` |

- F2 is a feature and 2.1 is its first subfeature. "2.1 done" means the user has read the files of that subfeature. "done" closes the whole feature.
- "check F2" means the review page once every build step is ✅. Before that it means the Feature plan, Implementation and the subfeature pages.
- If subfeatures are approved separately ("approve 2.1"), use the one the user names, or else the first unfinished one.
- A bare link to a feature that is not approved: say so and stop.

## Start
1. Every feature starts from a confirmed project plan in Notion. If there is none, stop and use `project-plan`.
2. Open the feature page. If there is none, create the row from the "AI Agent Cowork Template" in the feature database, named with number and title, for example "F2 User login". If the project has no such database, ask where feature pages should go.
3. Right after the project plan is confirmed, every feature gets a **short page**: only the Goal section of its Feature plan, with "Short page, not approved" in the top line. The user reads them all in one go, and that is not an approval to build. Everything else is written just before the build, because early details go out of date.
4. Read only the subpage for the current phase, and only the parts of the project plan this feature needs, with its line under "Notes for the Feature plans".
5. **Research, only when needed:** if the feature needs a tool or method that is new to the user and not chosen in the project plan, add a Research subpage, compare the options and recommend one.

## Two pages
The user reads and approves the **Feature plan**, in about ten minutes. **Implementation** is for the building agent, and holds the user's own steps. One approval covers both, and no fact is on both pages. One exception, because the user may not read Implementation first: their own steps, the cost, the largest risk and anything hard to undo are on the Feature plan too, in one line each.

Set the pages to full width, and make tables as wide as the page. Do not link to the project plan, because an agent may open it and spend tokens on it.

### Feature plan
Sections in this order:
- **Approval**, one line: "Not approved yet", or "Approved" with the date, per subfeature if they are approved separately.
- **Goal:** why we build this, two or three lines on what the user will learn, a small table of the subfeatures (what each delivers, and what works after it), then one line each for the user's part, the cost and the largest risk. No scope section.
- **Decisions**, two tables:
  - **For you:** number, decision, recommendation with its reason, and the other option with its cost. Start the decision with **Read this** when it sets what a number or label means, is hard to undo, costs money or touches security, and say in one sentence why it matters. Otherwise start with **Safe to accept**. There is no column for the user's answer: the user comments, and you update the recommendation. Once agreed it starts with "Agreed (date)". Ask each decision only here. If the feature takes in outside data, read the source's terms first (licence, scripts, limits), then ask how the data arrives (script or by hand) and whether it is loaded once or refreshed.
  - **Design choices I made:** at most five technical choices the user need not decide, one short sentence per cell: Choice, Instead of, Why, ADR (yes only when it affects several features or is expensive to reverse; the build writes it).
- **Metrics**, only when the feature adds or changes a number: one line that names the rows of the Metrics page.
- **Change log:** changes to this plan only, without version numbers.

### Metrics page
One page per project, next to the project plan. It has a row for every number the project shows or ranks by: plain meaning, the way from the source field to the metric, the grain, unit and date, what is missing or could mislead, and the range that would look right. Write the range before seeing the result. A number that is not built yet is "Planned (F2)", and the build changes that to "Live" after the release. The user owns the definitions: ask them to challenge the grain, the rows left out and the wording. A changed definition is a decision, so it goes in "For you".

### Implementation
It holds what the subfeatures share. Each subfeature has its own page under it, named like "2.1 Name", and its top callout says that a build session reads only Implementation and the page it builds. With only one subfeature, everything is on Implementation.

Open sections of Implementation: **Build order**, then the links to the subfeature pages in that order. Build order is one table with a row per session: Done (⬜ or ✅), Session, Subfeature, Steps, What it delivers, Ends when. 2.1 is built, released and checked before 2.2 starts, so each can be undone on its own. One session builds one subfeature. If a step of the user in the middle will probably take more than an hour, the session ends there.

Open sections of a subfeature page:
- **Pull requests:** PR, Steps, What it delivers, Checked by. One to three small ones. If it needs more, split the subfeature. Put steps together when they only make sense when tested together.
- **Build steps:** one table for the agent and the user: Done (⬜ or ✅), # (continuous over the whole feature), Step, What we do, Who, Where. No file list.
- **Your actions:** how the user does their rows. See below.
- **Check it in production**, only when the release changes what runs there. The user learns here what was built, and checks it, because the agent can't read production. Plan it now; the build corrects it.
  - **What runs:** a table in run order: Model (or job), Built from, What it does, Kind (view, table, incremental). Name the command of the release.
  - **Queries for you:** two to five read-only queries to paste into the console of the database, with full table names. Each says what it shows, the expected result and about how much it reads or costs. Start with one that explains the model, such as one order followed from raw to gold, and end with one that would reveal a fault.

Closed agent toggle on both kinds of page, each with only its own facts:
- **Done when:** the acceptance criteria, and one line on what is left out.
- **Facts for the build**, if any: only what the building agent cannot find in the repo or on the other pages, such as source rules, fixed values, known traps, and what the plan expects from a feature that is not built yet.
- **What I tested before planning**, only when a decision rests on it: the question, the small throwaway test in the sandbox, the result, and what is still unproven. Delete the test afterwards.
- **How it is tested:** only what is special for this feature. If it produces data, say how the results are compared with the ranges on the Metrics page.
- **Production and risks:** a table with two to five rows: what can fail, how we notice, how we undo it. Fit it to the project: bad input is caught before the release, a one-time load needs no monitoring system, and a way back is tried once in the sandbox. Say what you left out and when it would be worth adding.

## Your actions
Logins, permissions, secrets, uploads and approvals are rows in the build steps table with the user under Who. "Your actions" on the same page explains each one under the same number, so the user can work from it alone.
- One toggle per step, with the number, the name and the place in its title. Inside: the **Purpose**, one checkbox per substep (3a, 3b), and the **Check** that shows it worked. The checkboxes are the user's own tracking.
- Every substep starts with its exact place (website and page, terminal and folder, Notion), then the exact clicks or commands, and what each command does.
- Write them with the first draft. The user does a step only after approval, when its turn comes.
- Setup, downloads and secrets come first, release approvals and final checks last. A step goes in the middle only when it needs something built first, and the plan says why.
- A step that deletes data comes only after a check that a copy exists somewhere else. Mark it as permanent.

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

**Only for a Feature plan:**
- A question that only asks to learn gets two or three lines and never holds up the approval. For more depth the user writes it under "Your questions", and the review answers it with the real code and numbers.
- Changes to project scope, stack or cost go on the project plan. Everything else stays on the feature's pages.

## Approval, and what comes next
1. Before asking for approval, check the Feature plan, Implementation and the subfeature pages for conflicts.
2. After "approve F2" in chat, make the final version (number 8 above) and write the date in the top line. Never write an approval the user did not give.
3. Stop. Do not build in this session. In a Claude project, ask the coordinator to start the build thread with the link to the feature page, once the user says to start. In a terminal, print: "Approved. Start a new session in the repo folder and paste this link:".

## Shared rules
*The same text is in the three feature skills.*
- **Pages.** A feature is one row in the feature database: a feature page (goal and links only) with the subpages Feature plan, Implementation, Questions & notes, and Review & Learning. The status is only in the top line of the Feature plan. Notion keeps why, what and what we learned. GitHub keeps code, proof and docs. Link, do not copy.
- **The only spec** is the approved Feature plan with its Implementation and subfeature pages, and the Metrics rows it names. The user's newest answer wins; if unclear, ask.
- **Questions & notes.** "Your questions" belongs to the user: never edit or tick it, and answer it only in the review. "Claude's notes" belongs to the agent, in a closed toggle: add lines with a small edit and never replace the page. Questions are numbered Q1, Q2a, and a number never changes.
- **Agent text stays closed,** in a toggle titled "For the agent (you can skip this)". Only what the user has to read stays open.
- **Write short.** Chat gets one line and a link. Explain the problem, the cause and why an option was chosen, and never invent, since this is article material.
- **Proof.** Never say something works without checking the merged diff and the test results. Link both.
- **Safety.** Never use the user's admin login or a production login, deploy to production, or approve a release. Never put a secret in Notion or chat; say where to paste it.
- **Save tokens.** Plan on a stronger model such as Opus, build and review on Sonnet. One session (a project thread or a terminal session) never both plans and builds. Use a subagent only for the independent review, a wide search or a long log. No agent fleets, loops or extra worktrees unless the user asks.
- **Read little from Notion.** Open pages by link, read each once per session, and send all changes in one update. Read again only after a warning, a failure or an edit by the user. After rewriting toggles, check them once.

## Changing this workflow
At most one round per feature, after its review, because many small updates cost more tokens than a build. Until then the user collects ideas under "Your questions".
1. Say in a line or two what would change and why, and wait for the user's yes.
2. Change the workflow repo in one pull request. Git history is the change log. "Which skill now" and "Shared rules" are the same in the three feature skills, and "Comments in rounds" is the same in `project-plan`, `feature-plan` and `feature-review`. Change every copy together.
3. Copy the whole `.claude/skills` folder into each project repo that uses it, and check with `diff -r` that nothing differs. Update the Notion feature template if it is affected.
4. A feature in progress finishes on the old version unless the user says otherwise.
