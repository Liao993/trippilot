---
name: "feature-plan"
description: "Plan one feature in Notion before any code: research and Feature plan. Use when starting a feature, writing or changing its Feature plan, answering comments on the plan (\"check F1.2\"), recording an approval (\"approve F1.2\"), or changing this workflow. To build an approved plan, use feature-build. For a whole project, use project-plan."
---

# Feature plan

First of three skills for one feature: **`feature-plan`**, then `feature-build`, then `feature-review`. This one ends when the user approves the Feature plan in chat. It never writes code. It usually runs in the planning agent's chat, not in the repo.

## Which skill now
Take the first row that fits, and load that skill if it is not this one.

| State of the feature | Skill |
| --- | --- |
| No Feature plan, no approval in its top line, or comments or approval on the plan | `feature-plan` |
| Approved, and a build step is still ⬜, also a step of the user | `feature-build` |
| Every build step ✅, or comments on the Review & Learning page, or "done" | `feature-review` |

With separate approvals, apply the table to the subfeature the user names, or else the first unfinished one. "check F1.2" means the Review page once every build step is ✅, and the Feature plan before that. The user pastes one link, usually the feature page; open the Feature plan from there for a plan, the Feature plan, Implementation and the page of the one subfeature being built for a build, and other subpages only when needed. A bare link to a feature that is not approved: say so and stop.

## Start
1. Every feature starts from a confirmed project plan in Notion. If there is none, stop and use the `project-plan` skill.
2. Start from the feature page. If the feature has no page yet, create the row from the "AI Agent Cowork Template" and name it with its number and title, for example "F1.2 User login". Create feature pages one at a time, only when each feature starts. If the project has no such database, ask where feature pages should go.
3. Read the feature page, then only the subpage for the current phase. Read only the parts of the project plan that this feature needs.

## Research, only when needed
Only when the feature needs a tool or method that is new to the user and not chosen in the project plan: add a Research subpage, compare the options and recommend one.

## Two pages: Feature plan and Implementation
Written by the planning agent, or by the building agent for a small feature. The **Feature plan** is what the user reads and approves, in about ten minutes. The **Implementation** page is for the building agent, and holds the user's own steps. One approval covers both. Never write the same fact on both pages.

Because the user may not read Implementation before approving, anything on it that they would want to know first goes on the Feature plan too, in one line: their own steps, the cost, the largest risk, and anything that is hard to undo.

Set these pages to full width and make every table as wide as the page, with narrow columns for ticks and numbers and wide ones for text. Do not link to the project plan, because an agent may open it and spend tokens on it.

### Feature plan
Sections in this order:
- **Approval**, one line at the top: "Not approved yet", or "Approved" with the date, per subfeature if they are approved separately. There is no review section and no box to tick.
- **Goal:** why we build this, two or three lines on what the user will learn, a small table of the subfeatures (what each delivers, and what works after it), then one line each for the user's part, the cost and the largest risk. No scope section.
- **Decisions**, two tables:
  - **For you:** number, decision, recommendation with its reason, and the other option with what it would cost. The decision cell starts with **Read this** when the choice sets what a number or label means to a reader, is hard to undo, costs money or touches security, and with **Safe to accept** otherwise. A "Read this" decision also says in one sentence why it matters, so the user does not have to ask. There is no column for the user's answer: the user comments, the agent replies in that thread and updates the recommendation. Once agreed, it starts with "Agreed (date)". Ask each decision only here. If the feature takes in outside data, read the source's terms first (licence, scripts, limits), then ask how the data arrives (script or by hand) and whether it is loaded once or refreshed.
  - **Design choices I made:** the technical choices the user need not decide, with the other option, why, and whether it needs an ADR (only when it affects several features or is expensive to reverse; the build writes it). Do not repeat a decision from the first table.
- **What I tested before planning**, only when a decision rests on it: the question, the small throwaway test, the result, and what is still unproven. It fits any kind of feature: a data model, an API, a library, a download. Test in the sandbox on data that is already there, and delete the test afterwards. It shows that an approach can work, not that the feature works.
- **Metrics**, only when the feature adds or changes a number: one line that names the rows of the Metrics page.
- **Change log.**

### Metrics page
One page per project, next to the project plan, never one per feature. It has a row for every number the project shows or ranks by: plain meaning, the way from the source field through each layer to the metric, the grain, unit and date, what is missing or could mislead, and the range or comparison that would look right. Write the range before seeing the result. A number that is not built yet is marked "Planned (F1.2)", and the build changes that to "Live" after the release. The agent drafts a definition and the user owns it: ask the user to challenge the grain, the rows left out and the wording. A changed definition is a decision, so it goes in "For you".

### Implementation
With two or more subfeatures, Implementation holds what they share, and each subfeature gets a page under it, named like "15.1 Name". A build session reads Implementation and only the page of the subfeature it builds, which saves tokens. Implementation says so in its top callout. With one subfeature there are no pages under it, and everything is on Implementation.

Sections of Implementation, in this order:
- **Done when:** the acceptance criteria, and one line on what is left out.
- **Facts for the build:** only what the building agent cannot find in the repo or on the other pages, such as source rules, fixed values and known traps. When the plan is written before an earlier feature is built, list here what it expects from that feature. Leave the section out when it is empty.
- **Build order:** one table with a row per session: Done (⬜ or ✅, ticked when all steps of the subfeature are), Session, Subfeature, Steps, What it delivers, Ends when. Subfeatures are built one after the other: 15.1 is finished, released and checked before 15.2 starts, so each one can be reviewed and undone on its own. One session builds one subfeature. If the user has a step in the middle that will probably take more than an hour, such as a download, the session ends there and the next one builds the rest.
- **Links to the subfeature pages**, in build order.

Each subfeature page holds three things, then only its own facts, tests and risks, so no line is on two pages:
- **Pull requests:** a small table with PR, Steps, What it delivers, Checked by. One to three small pull requests per subfeature. If it needs more, split the subfeature in the plan. Put steps together when they only make sense when reviewed and tested together.
- **Build steps:** one table for the agent and the user, with the columns Done (⬜ or ✅), # (continuous numbers over the whole feature), Step, What we do, Who, Where. No file list.
- **Your actions:** how the user does their rows of that table. See the next section.
- **How it is tested:** a short table with only what is special for this feature. A feature that produces data says how the results are compared with the ranges on the Metrics page.
- **Production and risks:** one short table with two to five rows: what can fail, how we notice, how we undo it. Fit it to the project: bad input is caught before the release, a one-time load needs a run summary and a failure message but no monitoring system, and a way back is tried once in the sandbox before the plan relies on it. Say what you left out and when it would be worth adding.

## Your actions
Some steps only the user can do: logins, permissions, secrets, uploads and approvals. They are rows in the build steps table with the user under Who. "Your actions" on the same page explains each one under the same number, so the user can work from it alone.
- Give each step its own toggle on the page of its subfeature, so the page looks short. The toggle title has the number, the name and the place.
- Inside, write the **Purpose**, then one checkbox per substep (3a, 3b), then the **Check** that shows it worked.
- Every substep starts with its exact place: the website or app and the page in it, the terminal and the folder, the building agent, or Notion. Then the exact clicks or commands, and what each command does.
- Write the section with the first draft. The user does a step only after approval, when its turn comes.
- Group the user's steps on the page of their subfeature, never in one block for the whole feature. Put setup, downloads and secrets first, and release approvals and final checks last. A user step goes in the middle only when it truly needs something built first, and the plan says why.
- The checkboxes are the user's own tracking.
- A step that deletes data comes only after a check that a copy exists somewhere else. Mark it as permanent.

## Comments in rounds
- The user reviews the whole page at once and comments in Notion, which does not notify the agent. A round starts when the user says so in chat, for example "check F1.2". Do not answer in the middle of a round, while the user is still typing.
- In each round, read all open comments with the comment tool, which quotes the text each one belongs to, answer every one in its thread, and update the page once, in the same round. A reply alone does not change the page. Update every section an answer affects, so the page says one thing.
- Answer in the same comment thread, in about 6 lines or less, with a small example. Put a longer answer at the bottom of that subpage and leave a pointer in the thread. Send one chat line per round, not per comment.
- Do not resolve the user's threads unless they ask. The user resolves a thread when satisfied, and replies to keep it open. Resolving is not approval.
- Edit pages in place; never create a new page per change. While a comment is open, change its text with a targeted edit after you replied, because replacing the page or the table row removes the thread from view.
- Update the decision table too, not only the sections. Repeat rounds until the plan is final. Do not only answer: say what you would improve in the plan and why, and disagree when you have a reason. The user replies only to disagree or to ask more.
- The user need not sort their comments. One that could change the plan gets a full answer and an update. One that asks to learn ("why do we do this?", "how does this work?") gets two or three lines and never holds up the approval; for more depth the user writes it under "Your questions", and the review answers it with the real code and numbers. An idea for the workflow waits for the round after the review.
- Highlight the changed text in color, mark it "Updated (date)", and add one line to the change log at the bottom of the Feature plan: date, what, why. The change log holds only changes to the plan, one line each. There is one per feature and no version numbers, because Notion keeps the page history.
- Changes to project scope, stack or cost go on the project plan. Everything else stays on the feature's pages.

## Approval, and what comes next
1. Before asking for approval, check the Feature plan, Implementation and the subfeature pages for conflicts. One approval covers them all.
2. The user approves in chat, for example "approve F1.2". A question, silence or a resolved comment is not approval.
3. Then make the final version without another round: take in the comments that are still open, mark the open recommendations as agreed, remove the highlights, and write the date in the top line. Ask first only if an open comment would change the scope, the cost or a decision.
4. Stop. Do not start the build in this session. In a Claude project, ask the coordinator to start the build thread with the link to the feature page, once the user says to start. In a terminal, print: "Approved. Start a new session in the repo folder and paste this link:". That session uses `feature-build`.

## Shared rules
- A feature is one row in the feature database: a feature page (goal and links only) with the subpages Feature plan (what the user reads and approves), Implementation (how it is built, with the ticks, and one page per subfeature under it when there are two or more), Questions & notes, and Review & Learning. An older feature without an Implementation page has those sections in its Feature plan. The status is only in the top line of the Feature plan. Notion keeps why, what and what we learned; GitHub keeps code, proof and docs. Link, do not copy.
- **Questions & notes:** "Your questions" belongs to the user, so never edit or tick it, and do not answer it before the review. "Claude's notes" belongs to the agent: add lines with a targeted edit and never replace the page.
- Reply in chat with one line and a link; anything long goes in Notion. Explain the problem, the cause and why an option was chosen, briefly and never invented, since this is article material.
- Never build before approval, and never write an approval the user did not give in chat. The approved Feature plan with its Implementation page and subfeature pages, and the rows of the Metrics page it names, is the only spec. The user's newest answer wins; if unclear, ask.
- Never say something works without checking the merged diff and the test results. Link both.
- Never use the user's admin login or a production login, never deploy to production, and never approve a release. Never put a secret in Notion or chat; say where to paste it.
- Save tokens: plan on a stronger model such as Opus, build and review on Sonnet. A session is a project thread or a terminal session, and one session never both plans and builds. Use a subagent only for the review, a wide search or a long log, and no agent fleets, loops or extra worktrees unless the user asks.
- Read little from Notion: open pages by link, read each once per session, send all changes in one update, and read again only after a warning, a failure or an edit by the user. After rewriting toggles, check them once.
- A cloud thread cannot reach the user's computer, so that work is a step of the user. Repo hooks may not run there; follow `AGENTS.md` yourself.

## Changing this workflow
Change the workflow at most once per feature, in one round after its review, because many small updates cost more tokens than a build. Until then the user collects ideas under "Your questions". Then:
1. Say in a line or two what would change and why, and wait for the user's yes.
2. Change the workflow repo in one pull request. Git history is the change log. "Which skill now" and "Shared rules" are the same text in `feature-plan`, `feature-build` and `feature-review`, and "Comments in rounds" starts with the same five rules in `feature-plan` and `feature-review`. Change every copy together.
3. Offer the same change to the saved skills in the user's account, and update the Notion feature template if it is affected.
4. Features already in progress finish on the old version unless the user says otherwise.
