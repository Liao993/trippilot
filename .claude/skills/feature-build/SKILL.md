---
name: "feature-build"
description: "Build and verify one feature from its approved Pre-plan, then write its review page. Use when the message is only a link to a Pre-plan page, when the user says to build or continue a feature, or reports own steps (\"step 3 done\"). Not for writing or approving the plan (feature-plan), or for comments on the review page and closing the feature (feature-review)."
---

# Feature build

Second of three skills for one feature: `feature-plan`, then **`feature-build`**, then `feature-review`. It builds the feature in the repo: build, verify, merge, pull request by pull request, then write the review page. One session builds one part of the plan, and the next part starts in a fresh session. The building agent does it.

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
3. Find the first ⬜ in the build steps table and continue there. The ticks show what earlier sessions finished. This session builds that step's part, as listed in "Order of work". If the last merged pull request is not ticked yet, tick it first.
4. Check the plan against the real code and against "Expected from earlier features". If something differs, follow "When the plan and the code differ".

## Build one pull request
1. Take the next pull request of the plan, on its own branch, test first. Work out the files and tests yourself, since the plan does not list them.
2. Solve routine problems yourself: a failing test, a library quirk, a small gap in the plan that changes no decision. Note it in the change log or the pull request.
3. Keep command output short, because it stays in the conversation and costs tokens: use quiet flags, print only the lines or counts you need, and save long output to a file and read the part that matters. When something fails, show the error, not the whole log.
4. Put decision records and doc changes in the same pull request as the code.
5. Verify as below, then merge as below.
6. After the merge, tick all steps of that pull request and add its link in one update, without reading the page again. In the approved Pre-plan, change only the ticks, the links, the change log, and what the user agreed to.
7. Go on to the next pull request of this part. Do not stop to report progress. At the end of the part, hand over.

## Hand over to a fresh session
Every message sends the whole conversation again, so a long session pays for its old test output on every turn. The ticks, the change log and the merged code hold all that the next session needs.
- A part is one to three pull requests, and usually ends where the plan waits for the user. If the plan names no parts, hand over after about three pull requests, or as soon as the conversation was summarized once. Never hand over in the middle of a pull request.
- First tick the steps, and write what the next session must know in the change log or the repo, not in chat.
- In a Claude project, ask the coordinator to start the next thread. Give it the Pre-plan link, the steps that are done, the steps that come next, anything not recorded yet, and whether a step or a release approval of the user must come first. If one must, tell the user what it is and hand over when it is done.
- In a terminal, print the Pre-plan link and ask the user to run `/clear` and paste it.

## Verify before merge
- During a step, run only the tests for the code you changed. Run the project's full check command once before you open the pull request. CI must be green. A repo without CI runs the full check in the session.
- A change that produces data gets a data quality check in the sandbox: row counts, keys and nulls. Run it on the real input the release will use, all of it when it is reachable. Test data does not show a blank row or a duplicate name in one source file.
- When the real files are only on the user's computer, the file check the user runs there applies the same rules as the release: blank rows, repeated names, keys, missing columns, currency. A file that fails it never reaches a release.
- **Independent review**, for a pull request that changes data logic, security or access, release or CI setup, or more than about 100 lines of code. Not for wording, docs or ticks. Start one read-only subagent on a mid-size model such as Sonnet. Give it only the diff and the plan's "Done when" and "How it is tested". Ask for bugs, missed acceptance criteria, and security or data risks, not style. Fix what is real and rerun the tests. One round, and a second only if a fix changed the design. This skill asking for it is the user's permission.
- The pull request has a "Verification" section: the commands and their results, the CI link, what the review found and how it was fixed, and what was not checked. "Done" without this evidence does not count.

## Merge
- If an independent review is required and no subagent can be started, don't merge: give the user the link.
- Merge your own pull request when CI is green and the review has no open finding. Never merge while a check fails.
- First check whether the merge starts a release. If a merge would deploy to production without the user's approval, don't merge: print the link and wait. If it only queues a release that waits for approval and the feature is not ready, merge only when the change is safe to release on its own, keep building, and tell the user not to approve that run. If it is not safe on its own, keep it on the branch and merge it together with the pull request that completes it.
- If the user asked to merge this feature themselves, print the link and what to check, and wait.
- Never deploy to production yourself, and never approve a release. The user does that. Before you ask for the approval, tell the user in a few lines what will be deployed: the pull requests, what changes for the data, what to upload first, and how to go back. Link the run, where the preview shows the same.
- The user should not have to notice a failed release. While one waits or runs, look at its status yourself: in a Claude project with a scheduled check, at most three and further apart each time, otherwise when the session continues. If part of it failed, find the cause, reproduce it in a test, open the fix, and tell the user what happened in plain words. Tick the step only after you saw the result.

## When to stop
Apart from the hand-over at the end of a part, stop only for: a step of the user, a missing approval, or a change that materially alters scope, architecture, security, cost or production setup. When you stop, say what you need and that the user can answer in this session. If they come back a day later or the session has grown long, a new session with the Pre-plan link costs less and continues from the ticks. While you wait, do the work that does not depend on the answer.

## After the last step
When every build step is ✅, load `feature-review` in this session and write the review page without being asked.

## Steps of the user
Some steps only the user can do: logins, permissions, secrets, uploads, approvals, and work this session cannot reach. They have the user under Who, and "Your actions" explains them under the same number.
- The plan puts them first or last, so the build does not wait in the middle.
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
