---
name: "feature-workflow"
description: "Run one feature through four phases: research, pre-plan, implementation, review and learning. Use when planning, building or reviewing a feature, answering comments on its Notion pages, or changing this workflow. For the plan of a whole project, use project-plan."
---

# Feature workflow

One feature is one row in the feature database, with an index page and two subpages: Pre-plan and Review & Learning. A Research subpage is added only when needed. Notion keeps why, what and what we learned. GitHub keeps the code, the proof, and the architecture and progress docs. Link between them; do not copy.

## Roles
The workflow works with any AI agent. The **planning agent** researches, plans and collects lessons (for example Claude Cowork or ChatGPT). The **building agent** has the repo and writes the code (for example Claude Code or Codex). Files that only one agent needs belong to the project's own repo and are planned in the feature that needs them.

## Before the first feature
Every feature starts from a confirmed project plan in Notion. If there is none, stop and use the `project-plan` skill. Whoever writes the Pre-plan checks this. The build relies on the approved Pre-plan. Create feature pages one at a time, only when each feature starts.

## Start
1. The planning agent starts from the feature's index page. The building agent starts from the approved Pre-plan, whose top line holds the approval date. If the feature has no page yet, the planning agent creates the row from the "AI Agent Cowork Template", only when the feature starts, and names it with its number and title, for example "F1.2 User login". If the project has no such database, ask where feature pages should go.
2. Planning agent: read the index page, then only the subpage for the current phase. Building agent: read only the approved Pre-plan, then build from it. After the merge, write in the Review subpage, which sits next to the Pre-plan under the same feature page. Open the feature page only to find that subpage. Whoever writes the Pre-plan reads only the parts of the project plan that this feature needs. Never open the project plan during the build.
3. Do one phase, reply in chat with one line and a link, then stop. Anything long goes in Notion, not chat.

## Phases
1. **Research** (planning agent). Only when the feature needs a tool or method that is new to the user and that the project plan has not chosen yet. Then add a Research subpage, compare the options and recommend one. Otherwise skip this phase.
2. **Pre-plan** (planning agent, or building agent for a small feature). Sections in this order: Decisions for you, Goal (why), Scope (what is in, what is out, when it is done), Facts the build needs, Design, Build steps, Your actions, How it is tested, Risks and cost, Change log. Do not link to the project plan, because an agent may open it and spend tokens on it. Write the few facts the build needs in the Pre-plan itself. Do not add links to the other subpages. Set the page to full width and make every table as wide as the page, with narrow columns for ticks and numbers and wide ones for text, so the user can review without much scrolling.
   - **Decisions for you** is a table: number, decision, recommendation. There is no column for the user's answer: the user comments on a recommendation, the agent replies in that thread and updates the recommendation. Once it is agreed, it starts with "Agreed (date)". Ask each decision only here, and never repeat it as a step. If the feature takes in outside data, read the source's terms first (licence, scripts, limits), then ask here how the data arrives (script or by hand) and whether it is loaded once or refreshed.
   - **Facts the build needs** includes "Expected from earlier features" when the plan is written before those features are built.
   - **Build steps** is the overview: one table for the agent and the user, with the columns Done (⬜ or ✅), # (continuous numbers), Step, Subfeature (such as 12.1, only if the feature has subfeatures), What we do, Who, Where. No file list. Above it, a small table **Pull requests** says how many there will be: PR, Steps, What it delivers, Checked by. Put steps together when they only make sense when reviewed and tested together, and keep each pull request small enough to review in one sitting.
   - **Your actions** is the detail: how the user does their rows of that table. See "Your actions" below.
   - **How it is tested** is a short table with only what is special for this feature.
   - **Approval** is one line at the top of the page: "Not approved yet", or "Approved" with the date, per subfeature if they are approved separately. There is no review section and no box to tick. Repeat review rounds until the user approves in chat, for example "approve F1.2". A question, silence or a resolved comment is not approval. Never write an approval that the user did not give. Before asking for approval, check the whole page for conflicts. When the user approves, make the final version without another round: take in the comments that are still open, mark the open recommendations as agreed, remove the highlights, and write the date in the top line. Ask first only if an open comment would change the scope, the cost or a decision.
3. **Implementation** (building agent, no subpage). Stop if the Pre-plan does not show an approval for this subfeature. Check the plan against the real code and against "Expected from earlier features" first. If something differs, stop, update the plan, add a change log line, and ask the user to review only the changed lines. Work out the files and tests yourself, since the plan does not list them. Build one pull request of the plan at a time, on its own branch, test first. During a step, run only the tests for the code you changed. Run the project's full check command once, before you open the pull request, not after every step. Keep command output short, because it stays in the conversation and costs tokens: use quiet flags, print only the lines or counts you need, and save long output to a file and read the part that matters. When something fails, show the error, not the whole log. Link the Pre-plan in the pull request, and merge when CI passes. When a step is finished, tick it in the build steps and add the pull request link. In the approved Pre-plan, change only the ticks, the links, the change log, and what the user agreed to. Keep problems, causes and fixes in the pull request until the Review.
   - **Stop after each pull request.** This is the default. Once it is merged and its steps are ticked, do not start the next one. Print: what was merged with its link, the next pull request or the user's next step, and "Run `/usage`, then `/clear` or open a new session, and paste this link:" with the link to the Pre-plan. The new session continues from the ticks. After the last pull request, say that the Review is next.
   - **Whole feature without stopping:** only when the user says so in chat, for example "build the whole feature". It counts for that feature only. Still stop for a step of the user, a missing approval, or a difference from the plan.
4. **Review & Learning** (building agent, then planning agent). The user learns here how the feature was built, so explain what matters and why, not syntax. Keep the page short: only the sections below, one table per section, one sentence per cell, tables as wide as the page. Put related facts in one table instead of adding a new table or section. After the merge, write:
   - **Summary:** what is on the main branch, in a few plain sentences.
   - **Files created or changed:** one table with File, Purpose, Skill and GitHub link. Purpose is one sentence: what the file does and why it matters. Skill names the area (DE data engineering, AE analytics engineering, AI AI engineering) and two to four standard terms that the file really shows, such as "DE: data ingestion, idempotency, ACID writes". Do not list functions or paste code. Under the table, one closed toggle may hold up to six questions to ask when building this again with new data.
   - **Test results**, with links, and what was not tested.
   - **Different from the plan:** a short list. Leave the approved Pre-plan as it is. Update another plan only when a later step would be wrong without it.
   - **Review findings:** finding, cause, fix. Make fixes in small pull requests, logged as "found in review, fixed in PR X".
   - **Learning notes:** one table with Decision, Why, and Be aware next time. Take the decisions from the plan answers, the build and the user's questions.
   - **Lessons and next steps:** up to three one-line lessons, then the next steps.

   When the user comments on the page, change what the comment asks for and keep the rest of the layout. Finished when the user says "done"; the planning agent then updates the index page and sets the row to Done.

Use a new session for each phase, and for each pull request in phase 3 unless the user asked for the whole feature. In Claude Code, run `/usage` before `/clear`.

## Rules
- Never build before approval. The approved Pre-plan is the only spec; do not create a second copy in the repo.
- Never report that something works without checking the merged diff and the test results. Link both. If you cannot read them, say so and leave the report to the building agent.
- Only the building agent changes code.
- Be specific about the problem, its cause, the fix, and why each option was chosen, since this is article material. Never invent a problem or a reason.
- Keep explanations short; the user learns through questions.

## Comments and changes
- The user's newest answer wins. After each answer or comment, update the decision table and every section it affects, so the page says one thing. If it is not clear which answer is newer, ask.
- Answer in the same comment thread, in about 6 lines or less, with a small example. Put a longer answer at the bottom of that subpage and leave a pointer in the thread. Do not resolve the user's threads unless they ask. The user resolves a thread when satisfied, and replies to keep it open. Resolving is not approval. Send one chat line per round, not per comment.
- The review is a conversation in rounds, as many as needed until the plan is final. The user reviews the whole page at once and comments in Notion, which does not notify the agent. A round starts when the user says so in chat, for example "check F1.2". Do not answer in the middle of a round, while the user is still typing.
- In each round, read all open comments, answer every one in its thread, and update the pages once, in the same round. A reply alone does not change the plan. Do not only answer: say what you would improve in the plan and why, and disagree when you have a reason. The user replies only to disagree or to ask more.
- Edit pages in place; never create a new page per change. Highlight the changed text in color, mark it "Updated (date)", and add one line to the change log at the bottom of the Pre-plan: date, what, why. There is one change log per feature and no version numbers, because Notion keeps the page history.
- Changes to project scope, stack or cost go on the project plan. Everything else stays on the feature's pages.

## Your actions
Some steps only the user can do: logins, permissions, secrets, uploads and approvals. They are rows in the build steps table with the user under Who. The section "Your actions" explains each one under the same number, so the user can work from this section alone.
- Give each step its own toggle, grouped by subfeature, so the page looks short. The toggle title has the number, the name and the place.
- Inside, write the **Purpose**, then one checkbox per substep (3a, 3b), then the **Check** that shows it worked.
- Every substep starts with its exact place: the website or app and the page in it, the terminal and the folder, the building agent, or Notion. Then the exact clicks or commands, and what each command does.
- Write the section with the first draft, so the user can review it. The user starts a subfeature only after approving it, because its steps can change during the review. Each step is done when its turn comes, not all in advance.
- The checkboxes are the user's own tracking. They do not start the agent. The user reports in chat, once for several steps if they like: "steps 1 to 3 done". The agent then checks them where it can, for example by listing the permissions. Where it has no access, it asks for the result, never a secret. Then it ticks the rows in the build steps table and continues.
- When the build reaches a step of the user, stop and print its number, where to do it, how to check it, and how to resume.
- If a new one comes up during the build, add it to the table, to this section and to the change log.

## Access and safety
- An agent never gets the user's admin login or a production login. It works with its own limited account. The user does admin work in the browser and approves every release.
- A step that deletes data comes only after a check that a copy exists somewhere else. Mark it as permanent.
- Never put secrets in Notion or chat. Say where to paste them, such as GitHub Secrets or a local .env file.

## Decision records (ADRs)
Write one only when a decision affects several features or is expensive to reverse. Save it as `docs/decisions/ADR-NNN-title.md` in the feature's pull request, with Context, Decision, Alternatives and Consequences. When a decision changes, write a new ADR and mark the old one superseded. Notion keeps only an index of links.

## Changing this workflow
When the user finds in the middle of a project that the workflow itself should change:
1. Say in a line or two what would change and why, and wait for the user's yes.
2. Change the workflow repo in one pull request. Git history is the change log.
3. Offer the same change to the saved skill (`feature-workflow`, `project-plan` or both), and update the Notion feature template if it is affected.
4. Features already in progress finish on the old version unless the user says otherwise.
