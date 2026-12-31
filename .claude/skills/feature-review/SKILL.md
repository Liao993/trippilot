---
name: "feature-review"
description: "Write the Review & Learning page of a feature after its build, answer comments on it, and close the feature. Use when every build step is ticked, when the user asks for the review, comments on the review page, or says the feature is \"done\". For comments on the plan, use feature-plan."
---

# Feature review

Last of three skills for one feature: `feature-plan`, then `feature-build`, then **`feature-review`**. This one ends when the user says "done". The building agent writes the page from the merged code, in a fresh session on a mid-size model such as Sonnet, which stays open while the user reads and comments. The planning agent can answer the comments and close the feature.

## Which skill now
Take the first row that fits, and load that skill if it is not this one.

| State of the feature | Skill |
| --- | --- |
| No Feature plan, no approval in its top line, or comments or approval on the plan | `feature-plan` |
| Approved, and a build step is still ⬜, also a step of the user | `feature-build` |
| Every build step ✅, or comments on the Review & Learning page, or "done" | `feature-review` |

With separate approvals, apply the table to the subfeature the user names, or else the first unfinished one. "check F1.2" means the Review page once every build step is ✅, and the Feature plan before that. The user pastes one link, usually the feature page; open the Feature plan from there for a plan, the Feature plan, Implementation and the page of the one subfeature being built for a build, and other subpages only when needed. A bare link to a feature that is not approved: say so and stop.

## Start
1. Read the Feature plan, Implementation with its subfeature pages, Questions & notes, the merged pull requests linked in the build steps, and their test results. Don't read the project plan to write the page.
2. Write in the Review & Learning subpage, which sits next to the Feature plan under the same feature page. Open the feature page only to find that subpage.
3. For a round of comments on a page that is already written, read only the Review page and its comments. Open the Feature plan or a pull request only when a comment needs it.

## The page
The building agent writes it as soon as the last build step is ticked, without being asked. The user reads it to learn what was built and to explain it in an interview at the level of a mid to senior engineer. Explain what matters and why, not syntax. Keep the first part a five-minute read: one sentence per cell, tables as wide as the page, only the sections below, and no section that just repeats another.

**The user's questions:** answer every line under "Your questions" inside the section where it fits, as part of the text, not as a list of questions and answers. Use a diagram when it explains faster. Only a question that fits in no section goes at the end of the page, under "Other questions". Then list under "Claude's notes" where each one was answered, and leave the user's own section as it is.

Read first:

- **Summary:** what is on the main branch, in a few plain sentences.
- **How it works:** at most five numbered steps that follow the data or the request from start to end, with one architecture or flow diagram when it helps. The user's "how" questions are answered here.
- **Three decisions:** one table with Decision, Other option, Why this one, and Price we pay. Pick the three an interviewer would ask about, from the plan answers, the build and the user's questions.
- **Production and company scale:** one table with the columns Area, Our project in production, Why that is enough for us, At a company or with 100 times the data, and Build it when. It teaches what fits the size of an application, and what would be over-engineering. Use three or four areas, only the ones this feature really touched: performance, monitoring, failure modes, security, cost, data quality, schema changes, scheduling and retries, data ownership. Prefer an area that earlier reviews did not cover. Use real numbers from this feature. If something was not measured, say so.
- **Say it in an interview:** a story of about five sentences (problem, what I did, hardest part, result), then three likely questions as closed toggles with short answers. The user answers out loud before opening each one, and can write "quiz me" for a short practice round in chat. The user does not write the code, so the story says what they decided, ran and checked, and that an AI agent wrote the code.
- **Explain it back** (in chat, not on the page): when the page is ready, ask the user for one decision, one failure and one trade-off in their own words, without notes. Answer each in a few lines: what was right, what was missing, and what a senior engineer would add. The user can skip it.

Reference, read when needed:

- **Files created or changed:** one table with File, Step, Purpose, Skill and GitHub link, sorted by step. Step is the subfeature and the step, such as "14.2, step 11". Purpose is one sentence: what the file does and why it matters. Skill names the area (DE data engineering, AE analytics engineering, AI AI engineering, SE software engineering) and two to four standard terms that the file really shows, such as "DE: data ingestion, idempotency, ACID writes". Do not list functions or paste code. Under the table, one closed toggle may hold up to six questions to ask when building this again with new data.
- **Verification:** the evidence, one table with Check, Subfeature ("all" if it covers everything), Result with its link, and What it caught. Keep the real order of testing: tests during a step, full check, independent review, CI, real files in the sandbox, release, row count checks, the user's check by hand. Leave out a row that did not happen. Under it, one line on what was not tested.
- **Different from the plan:** a short list. Leave the approved plan as it is. Update another plan only when a later step would be wrong without it.
- **Lessons and next steps:** up to three one-line lessons, taken from "Claude's notes", then the next steps. Each next step says where it goes, as in the next section.

Architecture and progress docs and decision records go in the pull requests with the code, not after the review. A problem found while writing the page is fixed in a small pull request: branch, test first, full check, and merge it yourself once CI is green and any needed review has no open finding.

## Improvements found after the build
The approved plan of a finished feature stays as it is.

| What was found | Where it goes |
| --- | --- |
| A bug, or something the plan promised | A small fix now, before the user says "done" |
| A small improvement with no new decision | One small pull request, noted under next steps |
| A new ability or a new design decision | The project plan, as a later feature |
| Useful only at a larger size | Stays in "Production and company scale", with its trigger |

## Comments in rounds
- The user reviews the whole page at once and comments in Notion, which does not notify the agent. A round starts when the user says so in chat, for example "check F1.2". Do not answer in the middle of a round, while the user is still typing.
- In each round, read all open comments with the comment tool, which quotes the text each one belongs to, answer every one in its thread, and update the page once, in the same round. A reply alone does not change the page. Update every section an answer affects, so the page says one thing.
- Answer in the same comment thread, in about 6 lines or less, with a small example. Put a longer answer at the bottom of that subpage and leave a pointer in the thread. Send one chat line per round, not per comment.
- Do not resolve the user's threads unless they ask. The user resolves a thread when satisfied, and replies to keep it open. Resolving is not approval.
- Edit pages in place; never create a new page per change. While a comment is open, change its text with a targeted edit after you replied, because replacing the page or the table row removes the thread from view.
- Change what the comment asks for and keep the rest of the layout.

## Finish, and what comes next
1. After writing the page, reply with one line and its link, and ask the user to comment and write "check F1.2", or to write "done".
2. When the user says "done", set the row and the top line of the Feature plan to Done, and the feature's status in the project plan's feature table if there is one. Change only that cell: find the plan by searching Notion for its title, without reading the whole plan, and tell the user if you can't find it. Silence or a resolved comment is not "done". The user may also set the row to Done themselves. Write no other closing document.
3. Stop, and tell the user to start a new thread in the project, or to run `/usage` and `/clear` in the terminal. The next feature starts with `feature-plan`, or with `feature-build` if its Feature plan is already approved.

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
