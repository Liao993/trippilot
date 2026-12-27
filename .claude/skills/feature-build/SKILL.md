---
name: "feature-build"
description: "Build and verify one feature from its approved Pre-plan, one subfeature per session. Use when the message is only a link to a feature page or Pre-plan, when the user says to build or continue a feature, or reports own steps (\"step 3 done\"). Not for writing or approving the plan (feature-plan), or for comments on the review page and closing the feature (feature-review)."
---

# Feature build

Second of three skills for one feature: `feature-plan`, then **`feature-build`**, then `feature-review`. It builds the feature in the repo: build, verify, merge, pull request by pull request. One session builds one subfeature, or a part of it, and the next one starts in a fresh session. The review page is written in its own session. The building agent does it.

## Which skill now
Look at the state of the feature first and take the first row that fits. If it names another skill, load that skill and follow it instead of this one.

| State of the feature | Skill |
| --- | --- |
| No Pre-plan yet, or its top line shows no approval, or the user comments on the plan or approves it | `feature-plan` |
| Approved, and the build steps table still has a ⬜, also when it is a step of the user | `feature-build` |
| Every build step is ✅, or the user comments on the Review & Learning page or says "done" | `feature-review` |

If subfeatures are approved separately, apply the table to the subfeature the user names. If the user names none, use the first one that is not finished. "check F1.2" means the Review page once every build step is ✅, and the Pre-plan before that. The user pastes one link, usually the feature page. Open the Pre-plan from there, and any other subpage only when this skill needs it. If the message is only a link and the Pre-plan is not approved, say so and stop; do not change the plan or build.

## Start
1. Open the Pre-plan from the link. Read this page, and "Claude's notes" on Questions & notes, which say what is waiting. Then build from them. Never open the project plan during the build.
2. Look for the approval date in the top line. If this subfeature has none, stop and say so. The user can write "check F1.2" for another review round or "approve F1.2".
3. Find the first ⬜ in the build steps, going through the subfeatures in order, and continue there. The ticks show what earlier sessions finished. If that step belongs to the user and they say it is done, check it first. This session builds that step's row in "Build order", and never starts a subfeature before the one above it is finished. If the last merged pull request is not ticked yet, tick it first.
4. Check the plan against the real code and against "Expected from earlier features". If something differs, follow "When the plan and the code differ".

## Build one pull request
1. Take the next pull request of the plan, on its own branch, test first. Work out the files and tests yourself, since the plan does not list them.
2. Solve routine problems yourself: a failing test, a library quirk, a small gap in the plan that changes no decision. Note it under "Claude's notes" if it is worth remembering.
3. Keep command output short, because it stays in the conversation and costs tokens: use quiet flags, print only the lines or counts you need, and save long output to a file and read the part that matters. When something fails, show the error, not the whole log. If only a long log can explain a failure, give the log file and one question to a read-only subagent on a small model such as Haiku. It starts empty, so it does not read this conversation.
4. Put decision records and doc changes in the same pull request as the code.
5. Verify as below, then merge as below.
6. Before you tick, add up to three lines for this pull request to the table under "Claude's notes": subfeature, what happened, what we did, the lesson, and the pull request. The session closes later, and the review is written from these lines. Write nothing if nothing is worth remembering.
7. After the merge, tick all steps of that pull request and add its link in one update, without reading the page again. In the approved Pre-plan, change only the ticks, the links, the change log, and what the user agreed to.
8. Go on to the next pull request of this session. Do not stop to report progress. At the end, hand over.

**Questions during the build:** answer in chat, in a few lines, what the user needs for a step or asks you directly. What they write under "Your questions" is for the review: do not answer it, and do not remind them of it.

## Hand over to a fresh session
Every message sends the whole conversation again, so a long session pays for its old test output on every turn. The ticks, "Claude's notes" and the merged code hold all that the next session needs.
- Hand over when the subfeature is finished, when the user has a step that will probably take more than an hour, after about three pull requests, or as soon as the conversation was summarized once. Never hand over in the middle of a pull request.
- First save the state: tick the steps, and write under "Claude's notes" what the next session must know, such as a waiting release run, never only in chat.
- **Nothing to wait for:** in a Claude project, ask the coordinator to start the next thread with the feature page link, the steps that are done and the steps that come next. Then resolve this thread. In a terminal, print the link and ask the user to run `/clear` and paste it.
- **A long step of the user comes next:** tell them what to do, save the state and resolve the thread. When they write "15.1 step 4 done" in the project chat, the coordinator starts a new thread, which checks the step and continues.
- **A short step comes next**, such as a release approval or a quick check: keep the thread open and check a release yourself. If nothing has happened after about 50 minutes, save the state and resolve the thread. After an hour the saved copy of the conversation expires, and one message in a long thread costs more than a fresh start.
- End every message that stops with where to answer: "write here", or "this thread is closed, write 15.1 step 4 done in the project chat". The user never has to guess, close a thread or run `/clear` in a project. Resolving deletes nothing.

## Verify before merge
- During a step, run only the tests for the code you changed. Run the project's full check command once before you open the pull request. CI must be green. A repo without CI runs the full check in the session.
- A change that produces data gets a data quality check in the sandbox: row counts, keys and nulls. Then check that the results are plausible: compare each business number with the range or comparison the plan expects, and read a few of the highest and lowest rows. Explain or fix a result outside it, and never widen the range just to pass. Run both checks on the real input the release will use, all of it when it is reachable. Test data does not show a blank row or a duplicate name in one source file.
- When the real files are only on the user's computer, the file check the user runs there applies the same rules as the release: blank rows, repeated names, keys, missing columns, currency. A file that fails it never reaches a release.
- **Independent review**, for a pull request that changes data logic, security or access, release or CI setup, or more than about 100 lines of code. Not for wording, docs or ticks. Start one read-only subagent on a mid-size model such as Sonnet. Give it only the diff and the plan's "Done when", "How it is tested" and business numbers. Ask for bugs, missed acceptance criteria, security or data risks, and any business number whose definition could mislead a reader, not style. Fix what is real and rerun the tests. One round, and a second only if a fix changed the design. This skill asking for it is the user's permission.
- The pull request has a "Verification" section: the commands and their results, the CI link, what the review found and how it was fixed, and what was not checked. "Done" without this evidence does not count.

## Merge
- If an independent review is required and no subagent can be started, don't merge: give the user the link.
- Merge your own pull request when CI is green and the review has no open finding. Never merge while a check fails.
- First check whether the merge starts a release. If a merge would deploy to production without the user's approval, don't merge: print the link and wait. If it only queues a release that waits for approval and the feature is not ready, merge only when the change is safe to release on its own, keep building, and tell the user not to approve that run. If it is not safe on its own, keep it on the branch and merge it together with the pull request that completes it.
- If the user asked to merge this feature themselves, print the link and what to check, and wait.
- Never deploy to production yourself, and never approve a release. The user does that. Before you ask for the approval, tell the user in a few lines what will be deployed: the pull requests, what changes for the data, what to upload first, and how to go back. Link the run, where the preview shows the same.
- The user should not have to notice a failed release. While one waits or runs, look at its status yourself: in a Claude project with a scheduled check, at most three and further apart each time, otherwise when the session continues. If part of it failed, find the cause, reproduce it in a test, open the fix, and tell the user what happened in plain words. Tick the step only after you saw the result.

## When to stop
Apart from the hand-over, stop only for: a step of the user, a missing approval, or a change that materially alters scope, architecture, security, cost or production setup. When you stop, say what you need and where to answer, as in the hand-over. While you wait, do the work that does not depend on the answer.

## After the last step
When every build step is ✅, do not write the review page here. Hand over: the coordinator starts a fresh thread on a mid-size model such as Sonnet with the feature page link, and that thread uses `feature-review`. In a terminal, ask the user to run `/clear` and paste the link. Then close this session.

## Steps of the user
Some steps only the user can do: logins, permissions, secrets, uploads, approvals, and work this session cannot reach. They have the user under Who, and "Your actions" explains them under the same number.
- The plan puts them first or last in their subfeature, so the build seldom waits in the middle.
- When the build reaches one, print its number, where to do it, how to check it, and how to resume. Do every step that does not depend on it first, then stop.
- The checkboxes in "Your actions" are the user's own tracking. They do not start you, and you do not tick them. The user reports in chat, once for several steps if they like: "steps 1 to 3 done".
- Then check the steps where you can, for example by listing the permissions. Where you have no access, ask for the result, never a secret. Then tick all rows you checked in one update and continue.
- If a new one comes up during the build, add it to the table, to "Your actions" and to the change log. Give it a toggle like the others: Purpose, one checkbox per substep that starts with its exact place, and the Check.
- A step that deletes data comes only after a check that a copy exists somewhere else. Mark it as permanent.

## When the plan and the code differ
- **Small difference** (a name, a path, a detail that changes no decision): do what fits the code, add one change log line (date, what, why), and go on.
- **Material difference** (scope, architecture, security, cost, production setup, or an agreed decision): stop. Update the Pre-plan in place, mark the changed text in color with "Updated (date)", add the change log line, and ask the user to review only the changed lines. Continue after the user agrees in chat. A change to project scope, stack or cost belongs on the project plan: tell the user, and leave it to a planning session.

## Decision records (ADRs)
Write one only when a decision affects several features or is expensive to reverse. Save it as `docs/decisions/ADR-NNN-title.md` in the feature's pull request, with Context, Decision, Alternatives and Consequences. When a decision changes, write a new ADR and mark the old one superseded. Notion keeps only an index of links.

## Shared rules
- One feature is one row in the feature database, with a feature page and three subpages: Pre-plan, Questions & notes, and Review & Learning. A Research subpage is added only when needed. The feature page holds only the goal and the links. The status is only in the top line of the Pre-plan, so it cannot go out of date in a second place. The cheat sheet is one shared page that is linked, not copied. Notion keeps why, what and what we learned. GitHub keeps the code, the proof, and the architecture and progress docs. Link between them; do not copy.
- **Questions & notes** has two sections. "Your questions" belongs to the user: never edit, move or tick anything there, and do not answer it during the build. "Claude's notes" belongs to the agent: errors, decisions and surprises, by subfeature. Add lines there with a targeted edit, and never replace the whole page, because the user may be typing on it.
- The **planning agent** researches, plans and collects lessons (for example Claude Cowork or ChatGPT). The **building agent** has the repo and writes the code (for example Claude Code or Codex). Only the building agent changes code. Files that only one agent needs belong to the project's own repo and are planned in the feature that needs them.
- One session plans a feature. Others build it, one per subfeature or part of one, and a fresh one writes the review page and stays open for the comments. Reply in chat with one line and a link. Anything long goes in Notion, not chat.
- Save tokens: plan on a stronger model such as Opus, because a plan is short and decides the most. Build and review on a mid-size one such as Sonnet, and ask the stronger one only when a hard design or bug is stuck. The model is set when a session starts, so planning and building never share one. Use a subagent only for the review, a wide search, or a long log. No parallel agent fleets, extra worktrees, loops or scheduled routines unless the user asks. The only exception is up to three checks of a waiting release.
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
