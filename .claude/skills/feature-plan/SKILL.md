---
name: "feature-plan"
description: "Plan one feature in Notion before any code: research and Pre-plan. Use when starting a feature, writing or changing its Pre-plan, answering comments on the plan (\"check F1.2\"), recording an approval (\"approve F1.2\"), or changing this workflow. To build an approved plan, use feature-build. For a whole project, use project-plan."
---

# Feature plan

First of three skills for one feature: **`feature-plan`**, then `feature-build`, then `feature-review`. This one ends when the user approves the Pre-plan in chat. It never writes code. It usually runs in the planning agent's chat, not in the repo.

## Which skill now
Look at the state of the feature first and take the first row that fits. If it names another skill, load that skill and follow it instead of this one.

| State of the feature | Skill |
| --- | --- |
| No Pre-plan yet, or its top line shows no approval, or the user comments on the plan or approves it | `feature-plan` |
| Approved, and the build steps table still has a ⬜, also when it is a step of the user | `feature-build` |
| Every build step is ✅, or the user comments on the Review & Learning page or says "done" | `feature-review` |

If subfeatures are approved separately, apply the table to the subfeature the user names. If the user names none, use the first one that is not finished. "check F1.2" means the Review page once every build step is ✅, and the Pre-plan before that. If the message is only a link and the Pre-plan is not approved, say so and stop; do not change the plan or build.

## Start
1. Every feature starts from a confirmed project plan in Notion. If there is none, stop and use the `project-plan` skill.
2. Start from the feature's index page. If the feature has no page yet, create the row from the "AI Agent Cowork Template" and name it with its number and title, for example "F1.2 User login". Create feature pages one at a time, only when each feature starts. If the project has no such database, ask where feature pages should go.
3. Read the index page, then only the subpage for the current phase. Read only the parts of the project plan that this feature needs.

## Research, only when needed
Written by the planning agent, only when the feature needs a tool or method that is new to the user and that the project plan has not chosen yet. Add a Research subpage, compare the options and recommend one. Otherwise skip it.

## Pre-plan
Written by the planning agent, or by the building agent for a small feature. Sections in this order: Decisions for you, Goal (why, and two or three lines on what the user will learn), Scope (what is in, what is out, and the acceptance criteria that say when it is done), Facts the build needs, Design, Build steps, Your actions, How it is tested, Production, risks and cost, Change log.

Do not link to the project plan, because an agent may open it and spend tokens on it. Write the few facts the build needs in the Pre-plan itself. Do not add links to the other subpages. Set the page to full width and make every table as wide as the page, with narrow columns for ticks and numbers and wide ones for text, so the user can review without much scrolling.

- **Approval** is one line at the top of the page: "Not approved yet", or "Approved" with the date, per subfeature if they are approved separately. There is no review section and no box to tick.
- **Decisions for you** is a table: number, decision, recommendation with its reason, and the other option with what it would cost. There is no column for the user's answer: the user comments on a recommendation, the agent replies in that thread and updates the recommendation. Once it is agreed, it starts with "Agreed (date)". Ask each decision only here, and never repeat it as a step. If the feature takes in outside data, read the source's terms first (licence, scripts, limits), then ask here how the data arrives (script or by hand) and whether it is loaded once or refreshed.
- **Facts the build needs** includes "Expected from earlier features" when the plan is written before those features are built.
- **Design** says which decisions need an ADR: only those that affect several features or are expensive to reverse. The build writes them.
- **Build steps** is the overview: one table for the agent and the user, with the columns Done (⬜ or ✅), # (continuous numbers), Step, Subfeature (such as 12.1, only if the feature has subfeatures), What we do, Who, Where. No file list. Above it, a small table **Pull requests** says how many there will be: PR, Steps, What it delivers, Checked by. Put steps together when they only make sense when reviewed and tested together, and keep each pull request small enough to review in one sitting.
- **Order of work**, above that table, splits the build into parts of one to three pull requests. Each part is built in its own session, to save tokens, and ends where the build waits for the user.
- **Your actions** is the detail: how the user does their rows of that table. See the next section.
- **How it is tested** is a short table with only what is special for this feature.
- **Production, risks and cost** is one short table: what can fail, how we notice, how we undo it, and what it costs. Two to five rows. Fit it to the project: bad input is caught before the release, a one-time load needs a run summary and a failure message but no monitoring system, and a way back is tried once in the sandbox before the plan relies on it. Say what you left out and when it would be worth adding.

## Your actions
Some steps only the user can do: logins, permissions, secrets, uploads and approvals. They are rows in the build steps table with the user under Who. The section "Your actions" explains each one under the same number, so the user can work from this section alone.
- Give each step its own toggle, grouped by subfeature, so the page looks short. The toggle title has the number, the name and the place.
- Inside, write the **Purpose**, then one checkbox per substep (3a, 3b), then the **Check** that shows it worked.
- Every substep starts with its exact place: the website or app and the page in it, the terminal and the folder, the building agent, or Notion. Then the exact clicks or commands, and what each command does.
- Write the section with the first draft, so the user can review it. The user starts a subfeature only after approving it, because its steps can change during the review. Each step is done when its turn comes, not all in advance.
- Order the build so the agent can keep working. Put the user's setup, downloads and secrets first, and their release approvals and final checks last. A user step goes in the middle only when it truly needs something built first, and the plan says why. A step the user can do early is done early, so the build does not wait.
- The checkboxes are the user's own tracking. They do not start the agent.
- A step that deletes data comes only after a check that a copy exists somewhere else. Mark it as permanent.

## Comments in rounds
- The user reviews the whole page at once and comments in Notion, which does not notify the agent. A round starts when the user says so in chat, for example "check F1.2". Do not answer in the middle of a round, while the user is still typing.
- In each round, read all open comments with the comment tool, which quotes the text each one belongs to, answer every one in its thread, and update the page once, in the same round. A reply alone does not change the page. Update every section an answer affects, so the page says one thing.
- Answer in the same comment thread, in about 6 lines or less, with a small example. Put a longer answer at the bottom of that subpage and leave a pointer in the thread. Send one chat line per round, not per comment.
- Do not resolve the user's threads unless they ask. The user resolves a thread when satisfied, and replies to keep it open. Resolving is not approval.
- Edit pages in place; never create a new page per change.
- Update the decision table too, not only the sections. Repeat rounds until the plan is final. Do not only answer: say what you would improve in the plan and why, and disagree when you have a reason. The user replies only to disagree or to ask more.
- Highlight the changed text in color, mark it "Updated (date)", and add one line to the change log at the bottom of the Pre-plan: date, what, why. There is one change log per feature and no version numbers, because Notion keeps the page history.
- Changes to project scope, stack or cost go on the project plan. Everything else stays on the feature's pages.

## Approval, and what comes next
1. Before asking for approval, check the whole page for conflicts.
2. The user approves in chat, for example "approve F1.2". A question, silence or a resolved comment is not approval.
3. Then make the final version without another round: take in the comments that are still open, mark the open recommendations as agreed, remove the highlights, and write the date in the top line. Ask first only if an open comment would change the scope, the cost or a decision.
4. Stop. Do not start the build in this session. In a Claude project, ask the coordinator to start the build thread with the link to the Pre-plan, once the user says to start. In a terminal, print: "Approved. Start a new session in the repo folder and paste this link:". Link the Pre-plan, not the feature page. That session uses `feature-build`.

## Shared rules
- One feature is one row in the feature database, with an index page and two subpages: Pre-plan and Review & Learning. A Research subpage is added only when needed. Notion keeps why, what and what we learned. GitHub keeps the code, the proof, and the architecture and progress docs. Link between them; do not copy.
- The **planning agent** researches, plans and collects lessons (for example Claude Cowork or ChatGPT). The **building agent** has the repo and writes the code (for example Claude Code or Codex). Only the building agent changes code. Files that only one agent needs belong to the project's own repo and are planned in the feature that needs them.
- One session plans a feature. Others build it, one per part of the build, and the last one writes the review page. Reply in chat with one line and a link. Anything long goes in Notion, not chat.
- Save tokens: plan on a stronger model such as Opus, because a plan is short and decides the most. Build and review on a mid-size one such as Sonnet, and ask the stronger one only when a hard design or bug is stuck. The model is set when a session starts, so planning and building never share one. Use a subagent only for the review or a wide search. No parallel agent fleets, extra worktrees, loops or scheduled routines unless the user asks. The only exception is up to three checks of a waiting release.
- A session is a thread in a Claude project or a terminal session in the repo. Both follow the same skills, and in a project a new thread takes the place of `/clear`. A cloud thread cannot reach the user's computer or a service that only that computer can log in to, so treat such work as a step of the user. The repo's hooks may not run in a thread, so follow the rules in `AGENTS.md` yourself.
- The building agent merges its own pull request once the checks are green and the review has no open finding. The user approves every production release, and can ask to merge themselves. Never merge while a check fails, and never deploy to production yourself.
- Never build before approval. The approved Pre-plan is the only spec; do not create a second copy in the repo. Never write an approval that the user did not give in chat.
- Never report that something works without checking the merged diff and the test results. Link both. If you cannot read them, say so and leave the report to the building agent.
- The user's newest answer wins. If it is not clear which answer is newer, ask.
- Be specific about the problem, its cause, the fix, and why each option was chosen, since this is article material. Never invent a problem or a reason. Keep explanations short; the user learns through questions.
- An agent never gets the user's admin login or a production login. It works with its own limited account. The user does admin work in the browser and approves every release.
- Never put secrets in Notion or chat. Say where to paste them, such as GitHub Secrets or a local .env file.
- Read little from Notion. A long page can cost 20,000 tokens and stays in the conversation. Read a page once per session and work from that copy. Do not read it again to check an update that went through without a warning. Read it again only when the user changed its text, an update failed or gave a warning, or the copy is no longer in the conversation. After rewriting toggles, read it once at the end and check them. Open pages by link instead of searching, and send all changes of one round in one update.
- To change the workflow itself, follow "Changing this workflow" in `feature-plan`.

## Changing this workflow
When the user finds in the middle of a project that the workflow itself should change:
1. Say in a line or two what would change and why, and wait for the user's yes.
2. Change the workflow repo in one pull request. Git history is the change log. "Which skill now" and "Shared rules" are the same text in `feature-plan`, `feature-build` and `feature-review`, and "Comments in rounds" starts with the same five rules in `feature-plan` and `feature-review`. Change every copy together.
3. Offer the same change to the saved skills in the user's account, and update the Notion feature template if it is affected.
4. Features already in progress finish on the old version unless the user says otherwise.
