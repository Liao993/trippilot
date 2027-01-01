---
name: "feature-review"
description: "Write the Review & Learning page of a feature after its build, answer comments on it, and close the feature. Use when every build step is ticked, when the user asks for the review, comments on the review page, or says the feature is \"done\". For comments on the plan, use feature-plan."
---

# Feature review

Last of three skills for one feature: `feature-plan`, `feature-build`, **`feature-review`**. It ends when the user says "done". The building agent writes the page from the merged code, in a fresh session that stays open while the user reads and comments.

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
1. Read the Feature plan, Implementation with its subfeature pages, Questions & notes, the merged pull requests linked in the build steps, and their test results. Don't read the project plan.
2. Write in the Review & Learning subpage of the feature page, once, after the user writes that the last subfeature is done.
3. For a round of comments, read only the review page and its comments. Open anything else only when a comment needs it.

## The page
The user reads it to learn what was built and to explain it in an interview at the level of a mid to senior engineer. Explain what matters and why, not syntax. The first part is a five-minute read: one sentence per cell, tables as wide as the page, only the sections below, and nothing said twice.

**The user's questions:** answer every line under "Your questions" inside the section where it fits, as part of the text, with its number where the answer starts, such as (Q3). Use a diagram when it explains faster. The page opens with a table "Where your questions are answered": number, a few words, section. A question without a number gets the next one in that table. Only a question that fits nowhere goes at the end, under "Other questions".

Read first:
- **How it works:** one or two sentences on what is on the main branch, then at most five numbered steps that follow the data or the request from start to end, with one diagram when it helps.
- **Three decisions:** one table with Decision, Other option, Why this one, and Price we pay. Pick the three an interviewer would ask about.
- **Production and company scale:** one table with Area, Our project in production, Why that is enough for us, At a company or with 100 times the data, and Build it when. It teaches what fits the size of an application, and what would be over-engineering. Use three or four areas this feature really touched: performance, monitoring, failure modes, security, cost, data quality, schema changes, scheduling and retries, data ownership. Prefer one that earlier reviews did not cover. Use real numbers, and say so if something was not measured.
- **Say it in an interview:** a story of about five sentences (problem, what I did, hardest part, result), then three likely questions as closed toggles with short answers, to answer out loud before opening. The user does not write the code, so the story says what they decided, ran and checked, and that an AI agent wrote the code.

In one closed toggle titled "Reference (open when needed)":
- **What was checked:** at most three lines: what was run, with links to the pull requests, what it caught, and what was not tested. Add what the user saw in the production queries, and link "Check it in production" instead of copying it.
- **Different from the plan:** a short list. Update another plan only when a later step would be wrong without it.

Open again, at the end:
- **Lessons and next steps:** up to three one-line lessons from "Claude's notes", then the next steps. Each says where it goes, as in the next section.

## Improvements found after the build
The approved plan of a finished feature stays as it is.

| What was found | Where it goes |
| --- | --- |
| A bug, or something the plan promised | A small pull request now, before the user says "done": test first, full check, and merge it yourself once CI is green and any needed review has no open finding |
| A small improvement with no new decision | Noted under next steps and built with the next feature |
| A new ability or a new design decision | The project plan, as a new or later feature, after the user says yes. See "When something differs or comes up" in `feature-build` |
| Useful only at a larger size | "Production and company scale", with its trigger |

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

## Finish, and what comes next
1. After writing the page, reply with one line and its link. Ask the user to comment and write "check F2", or to write "done".
2. **Explain it back,** in chat: ask the user for one decision, one failure and one trade-off in their own words, without notes. Answer each in a few lines: what was right, what was missing, and what a senior engineer would add. The user can skip it, or write "quiz me" for a short practice round.
3. When the user says "done", set the row and the top line of the Feature plan to Done, and the feature's status in the project plan's feature table if there is one. Find the plan by searching Notion for its title, change only that cell, and tell the user if you can't find it. Write no other closing document.
4. Stop. The next feature starts in a new thread, or after `/clear` in the terminal, with `feature-plan`, or with `feature-build` if it is already approved.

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
