---
name: "feature-build"
description: "Build one feature from its approved Pre-plan, one pull request at a time. Use when the message is only a link to a Pre-plan page, when the user says to build or continue a feature, or reports own steps (\"step 3 done\"). Not for writing or approving the plan (feature-plan) or for the review after the build (feature-review)."
---

# Feature build

Second of three skills for one feature: `feature-plan`, then **`feature-build`**, then `feature-review`. This one ends when every build step is ticked. The building agent does it, in the repo.

## Which skill now
Look at the state of the feature first and take the first row that fits. If it names another skill, load that skill and follow it instead of this one.

| State of the feature | Skill |
| --- | --- |
| No Pre-plan yet, or its top line shows no approval, or the user comments on the plan or approves it | `feature-plan` |
| Approved, and the build steps table still has a ⬜, also when it is a step of the user | `feature-build` |
| Every build step is ✅, or the user comments on the Review & Learning page or says "done" | `feature-review` |

If subfeatures are approved separately, apply the table to the subfeature the user names. If the user names none, use the first one that is not finished. "check F1.2" means the Review page once every build step is ✅, and the Pre-plan before that. If the message is only a link and the Pre-plan is not approved, say so and stop; do not change the plan or build.

## Start
1. Open the Pre-plan from the link. Read only this page, then build from it. Never open the project plan during the build.
2. Look for the approval date in the top line. If this subfeature has none, stop and say so. The user can write "check F1.2" for another review round or "approve F1.2".
3. Find the first ⬜ in the build steps table and continue there. The ticks show what earlier sessions finished. If the last merged pull request is not ticked yet, tick it first.
4. Check the plan against the real code and against "Expected from earlier features". If something differs, follow "When the plan and the code differ".

## Build one pull request
1. Take the next pull request of the plan, on its own branch, test first. Work out the files and tests yourself, since the plan does not list them.
2. During a step, run only the tests for the code you changed. Run the project's full check command once, before you open the pull request, not after every step.
3. Keep command output short, because it stays in the conversation and costs tokens: use quiet flags, print only the lines or counts you need, and save long output to a file and read the part that matters. When something fails, show the error, not the whole log.
4. Link the Pre-plan in the pull request. When CI passes, print the link and what to check, then wait for the user to merge. Keep problems, causes and fixes in the pull request until the Review.
5. After the merge, tick all steps of that pull request and add its link in one update, without reading the page again. In the approved Pre-plan, change only the ticks, the links, the change log, and what the user agreed to.
6. **Stop after each pull request.** This is the default. Once it is merged and its steps are ticked, do not start the next one. Print what was merged with its link, then what comes next:
   - Another pull request: name it, then "Start a new thread in the project, or run `/usage` and `/clear` in the terminal, and paste this link:" with the link to the Pre-plan. The new session continues from the ticks.
   - A step of the user: print it as described under "Steps of the user".
   - Every step is ✅: the same line, and say that the Review is next. That session uses `feature-review`.

**Whole feature without stopping:** only when the user says so in chat, for example "build the whole feature". You then merge each pull request yourself when CI passes. It counts for that feature only. Still stop for a step of the user, a missing approval, or a difference from the plan, and stop before the Review.

## Steps of the user
Some steps only the user can do: logins, permissions, secrets, uploads, approvals, and work this session cannot reach. They have the user under Who, and "Your actions" explains them under the same number.
- When the build reaches one, stop and print its number, where to do it, how to check it, and how to resume.
- The checkboxes in "Your actions" are the user's own tracking. They do not start you, and you do not tick them. The user reports in chat, once for several steps if they like: "steps 1 to 3 done".
- Then check the steps where you can, for example by listing the permissions. Where you have no access, ask for the result, never a secret. Then tick all rows you checked in one update and continue.
- If a new one comes up during the build, add it to the table, to "Your actions" and to the change log. Give it a toggle like the others: Purpose, one checkbox per substep that starts with its exact place, and the Check.
- A step that deletes data comes only after a check that a copy exists somewhere else. Mark it as permanent.

## When the plan and the code differ
Stop. Update the Pre-plan in place, mark the changed text in color with "Updated (date)", add one change log line (date, what, why), and ask the user to review only the changed lines. Continue after the user agrees in chat. A change to project scope, stack or cost belongs on the project plan: tell the user, and leave it to a planning session.

## Decision records (ADRs)
Write one only when a decision affects several features or is expensive to reverse. Save it as `docs/decisions/ADR-NNN-title.md` in the feature's pull request, with Context, Decision, Alternatives and Consequences. When a decision changes, write a new ADR and mark the old one superseded. Notion keeps only an index of links.

## Shared rules
- One feature is one row in the feature database, with an index page and two subpages: Pre-plan and Review & Learning. A Research subpage is added only when needed. Notion keeps why, what and what we learned. GitHub keeps the code, the proof, and the architecture and progress docs. Link between them; do not copy.
- The **planning agent** researches, plans and collects lessons (for example Claude Cowork or ChatGPT). The **building agent** has the repo and writes the code (for example Claude Code or Codex). Only the building agent changes code. Files that only one agent needs belong to the project's own repo and are planned in the feature that needs them.
- Do one phase per session, reply in chat with one line and a link, then stop. Anything long goes in Notion, not chat.
- A session is a thread in a Claude project or a terminal session in the repo. Both follow the same skills, and in a project a new thread takes the place of `/clear`. A cloud thread cannot reach the user's computer or a service that only that computer can log in to, so treat such work as a step of the user. The repo's hooks may not run in a thread, so follow the rules in `AGENTS.md` yourself.
- The user checks and merges every pull request. Merge one yourself only when the user asks for it in chat, and never while a check fails.
- Never build before approval. The approved Pre-plan is the only spec; do not create a second copy in the repo. Never write an approval that the user did not give in chat.
- Never report that something works without checking the merged diff and the test results. Link both. If you cannot read them, say so and leave the report to the building agent.
- The user's newest answer wins. If it is not clear which answer is newer, ask.
- Be specific about the problem, its cause, the fix, and why each option was chosen, since this is article material. Never invent a problem or a reason. Keep explanations short; the user learns through questions.
- An agent never gets the user's admin login or a production login. It works with its own limited account. The user does admin work in the browser and approves every release.
- Never put secrets in Notion or chat. Say where to paste them, such as GitHub Secrets or a local .env file.
- Read little from Notion. A long page can cost 20,000 tokens and stays in the conversation. Read a page once per session and work from that copy. Do not read it again to check an update that went through without a warning. Read it again only when the user changed its text, an update failed or gave a warning, or the copy is no longer in the conversation. After rewriting toggles, read it once at the end and check them. Open pages by link instead of searching, and send all changes of one round in one update.
- To change the workflow itself, follow "Changing this workflow" in `feature-plan`.
