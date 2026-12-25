---
name: "feature-review"
description: "Write the Review & Learning page of a feature after its build, answer comments on it, and close the feature. Use when every build step is ticked, when the user asks for the review, comments on the review page, or says the feature is \"done\". For comments on the plan, use feature-plan."
---

# Feature review

Last of three skills for one feature: `feature-plan`, then `feature-build`, then **`feature-review`**. This one ends when the user says "done". The building agent writes the page from the merged code. The planning agent can answer the comments and close the feature.

## Which skill now
Look at the state of the feature first and take the first row that fits. If it names another skill, load that skill and follow it instead of this one.

| State of the feature | Skill |
| --- | --- |
| No Pre-plan yet, or its top line shows no approval, or the user comments on the plan or approves it | `feature-plan` |
| Approved, and the build steps table still has a ⬜, also when it is a step of the user | `feature-build` |
| Every build step is ✅, or the user comments on the Review & Learning page or says "done" | `feature-review` |

If subfeatures are approved separately, apply the table to the subfeature the user names. If the user names none, use the first one that is not finished. "check F1.2" means the Review page once every build step is ✅, and the Pre-plan before that. If the message is only a link and the Pre-plan is not approved, say so and stop; do not change the plan or build.

## Start
1. Read the Pre-plan, the merged pull requests linked in its build steps, and their test results. Don't read the project plan to write the page.
2. Write in the Review & Learning subpage, which sits next to the Pre-plan under the same feature page. Open the feature page only to find that subpage.
3. For a round of comments on a page that is already written, read only the Review page and its comments. Open the Pre-plan or a pull request only when a comment needs it.

## The page
The building agent writes it right after the last build step, without being asked. The user reads it to learn what was built and to explain it in an interview at the level of a mid to senior engineer. Explain what matters and why, not syntax. Keep the first part a five-minute read: one sentence per cell, tables as wide as the page, only the sections below, and no section that just repeats another.

Read first:

- **Summary:** what is on the main branch, in a few plain sentences.
- **How it works:** at most five numbered steps that follow the data or the request from start to end.
- **Three decisions:** one table with Decision, Other option, Why this one, and Price we pay. Pick the three an interviewer would ask about, from the plan answers, the build and the user's questions.
- **In production:** one table with the rows Failure modes, Security, Performance, Scale and Cost, and the columns What happens here and What a senior engineer would do next. Use real numbers from this feature. If something was not measured, say so.
- **Say it in an interview:** a story of about five sentences (problem, what I did, hardest part, result), then three likely questions as closed toggles with short answers. The user answers out loud before opening each one, and can write "quiz me" for a short practice round in chat. The user does not write the code, so the story says what they decided, ran and checked, and that an AI agent wrote the code.
- **Explain it back** (in chat, not on the page): when the page is ready, ask the user for one decision, one failure and one trade-off in their own words, without notes. Answer each in a few lines: what was right, what was missing, and what a senior engineer would add. The user can skip it.

Reference, read when needed:

- **Files created or changed:** one table with File, Purpose, Skill and GitHub link. Purpose is one sentence: what the file does and why it matters. Skill names the area (DE data engineering, AE analytics engineering, AI AI engineering, SE software engineering) and two to four standard terms that the file really shows, such as "DE: data ingestion, idempotency, ACID writes". Do not list functions or paste code. Under the table, one closed toggle may hold up to six questions to ask when building this again with new data.
- **Verification:** the evidence, with links: tests, CI, data quality checks, what the independent review found and how it was fixed, and what was not tested.
- **Different from the plan:** a short list. Leave the approved Pre-plan as it is. Update another plan only when a later step would be wrong without it.
- **Lessons and next steps:** up to three one-line lessons, then the next steps.

Architecture and progress docs and decision records go in the pull requests with the code, not after the review. A problem found while writing the page is fixed in a small pull request: branch, test first, full check, and merge as in the shared rules.

## Comments in rounds
- The user reviews the whole page at once and comments in Notion, which does not notify the agent. A round starts when the user says so in chat, for example "check F1.2". Do not answer in the middle of a round, while the user is still typing.
- In each round, read all open comments with the comment tool, which quotes the text each one belongs to, answer every one in its thread, and update the page once, in the same round. A reply alone does not change the page. Update every section an answer affects, so the page says one thing.
- Answer in the same comment thread, in about 6 lines or less, with a small example. Put a longer answer at the bottom of that subpage and leave a pointer in the thread. Send one chat line per round, not per comment.
- Do not resolve the user's threads unless they ask. The user resolves a thread when satisfied, and replies to keep it open. Resolving is not approval.
- Edit pages in place; never create a new page per change.
- Change what the comment asks for and keep the rest of the layout.

## Finish, and what comes next
1. After writing the page, reply with one line and its link, and ask the user to comment and write "check F1.2", or to write "done".
2. When the user says "done", set the row and the index page to Done, and the feature's status in the project plan's feature table if there is one. Change only that cell: find the plan by searching Notion for its title, without reading the whole plan, and tell the user if you can't find it. Silence or a resolved comment is not "done". The user may also set the row to Done themselves. Write no other closing document.
3. Stop, and tell the user to start a new thread in the project, or to run `/usage` and `/clear` in the terminal. The next feature starts with `feature-plan`, or with `feature-build` if its Pre-plan is already approved.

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
