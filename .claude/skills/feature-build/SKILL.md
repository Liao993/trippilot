---
name: "feature-build"
description: "Build and verify one feature from its approved Feature plan, one subfeature per session. Use when the message is only a link to a feature page or Feature plan, when the user says to build or continue a feature, or reports own steps (\"step 3 done\"). Not for writing or approving the plan (feature-plan), or for comments on the review page and closing the feature (feature-review)."
---

# Feature build

Second of three skills for one feature: `feature-plan`, **`feature-build`**, `feature-review`. The building agent builds, verifies and merges, one pull request at a time. One session builds one subfeature, or a part of it.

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
1. From the link, read the Feature plan, Implementation, the page of the subfeature you build, and "Claude's notes" on Questions & notes, which say what is waiting. Read the Metrics page if the plan names rows of it. Leave the other subfeature pages and the project plan closed.
2. Build the subfeature the user names, or else the first one not ticked in "Build order". Never start one before the one above it is finished.
3. Check the approval date in the top line of the Feature plan. If this subfeature has none, stop and say so.
4. Continue at the first ⬜ of its build steps. If that step belongs to the user and they say it is done, check it first. If the last merged pull request is not ticked yet, tick it first.
5. Check the plan against the real code and "Facts for the build". If something differs, see "When something differs or comes up".

## Build one pull request
1. Take the next pull request of the plan, on its own branch, test first. Work out the files and tests yourself.
2. Solve routine problems yourself: a failing test, a library quirk, a small gap that changes no decision.
3. Keep command output short, because it stays in the conversation: quiet flags, only the lines you need, long output in a file. If only a long log can explain a failure, give the file and one question to a read-only subagent on a small model such as Haiku.
4. Put decision records and doc changes in the same pull request as the code. Write an ADR only when a decision affects several features or is expensive to reverse: `docs/decisions/ADR-NNN-title.md` with Context, Decision, Alternatives and Consequences. When a decision changes, write a new one and mark the old one superseded.
5. Verify, then merge, as below.
6. Add up to three lines to the table under "Claude's notes" if something is worth remembering: subfeature, what happened, what we did, the lesson, the pull request. The review is written from these lines.
7. Tick all steps of that pull request and add its link in one update. With the last step of the subfeature, tick its row in "Build order" too. On the approved pages change only the ticks, the links, the change log, the status of a released metric, and what the user agreed to.
8. Go on to the next pull request without a progress report. After the last one, do "Files to read".

**Questions during the build:** answer in chat, in a few lines, what the user asks there. Comments wait for "check F2". Then answer them between two pull requests, as in the section "Comments in rounds" of `feature-plan`. Don't answer "Your questions" or remind the user of them.

## Verify
- During a step, run only the tests for the code you changed. Run the full check command once before you open the pull request. CI must be green. A repo without CI runs the full check in the session.
- **Data:** check row counts, keys and nulls in the sandbox. Then compare each number with its range on the Metrics page, and read a few of the highest and lowest rows. Explain or fix a result outside the range, and never widen it just to pass. Use the real input of the release, all of it when it is reachable, because test data does not show a blank row or a duplicate name.
- When the real files are only on the user's computer, the file check they run there applies the same rules as the release: blank rows, repeated names, keys, missing columns. A file that fails it never reaches a release.
- **Independent review**, for a pull request that changes data logic, security or access, release or CI setup, or more than about 100 lines of code. Not for wording, docs or ticks. Start one read-only subagent on a mid-size model such as Sonnet; this skill is the user's permission. Give it only the diff, "Done when", "How it is tested" and the metric definitions. Ask for bugs, missed criteria, security or data risks, and numbers that could mislead, not style. Fix what is real and rerun the tests. Do a second round only if a fix changed the design.
- The pull request has a "Verification" section: commands and results, the CI link, what the review found and how it was fixed, and what was not checked.

## Merge
- Merge your own pull request when CI is green and the review has no open finding. If a required review can't be run, or the user wants to merge this feature themselves, give them the link and what to check, and wait.
- First check whether the merge starts a release. If it would deploy without the user's approval, don't merge: send the link and wait. If it only queues a release and the feature is not ready, merge only what is safe to release on its own, and tell the user not to approve that run. Otherwise keep it on the branch until the pull request that completes it.
- Before you ask the user to approve a release, say in a few lines what will be deployed: the pull requests, what changes for the data, what to upload first, and how to go back. Link the run.
- In the same update, correct "Check it in production" on the subfeature page: the models that really run, in run order, and queries you ran in the sandbox with the sandbox table names. Write the production names, the expected result and the cost into the page. Say which expected results are only an estimate, because production holds more data.
- After the release, ask the user to run these queries and report what differs. Their run is a row in the build steps. Never run them yourself with a production login.
- While a release waits or runs, look at its status yourself: with a scheduled check, at most three and further apart each time, otherwise when the session continues. If part of it failed, find the cause, reproduce it in a test, open the fix, and tell the user in plain words. Tick the step only after you saw the result.

## Steps of the user
- Do every step that does not depend on it first. Then print its number, where to do it, how to check it and how to resume, and stop.
- The user reports in chat, for example "steps 1 to 3 done". Check them where you can, for example by listing the permissions. Where you have no access, ask for the result, never a secret. Then tick all checked rows in one update. Never tick the boxes in "Your actions".
- A new step goes in the table, in "Your actions" and in the change log. It gets a toggle like the others: Purpose, one checkbox per substep that starts with its exact place, and the Check. A step that deletes data comes only after a check that a copy exists somewhere else. Mark it as permanent.

## When something differs or comes up
The plan does not fit the code, or you or the user find something new. The user decides, and the agent updates every page.

| What it is | Where it goes | Does the user say yes first? |
| --- | --- | --- |
| A name, a path or a detail that changes no decision | This feature's pages, with one change log line | No |
| Something that changes scope, architecture, security, cost, production or an agreed decision of this feature | This Feature plan, and the project plan if its row changes | Yes |
| Something useful with its own topic | The project plan, as a new feature | Yes |
| A change to another feature, or to the order, tools or cost | The project plan, and the pages of that feature | Yes |

1. **Ask** in a small table "Waiting for you" at the top of Questions & notes: what was found, where it belongs, what it costs in time or money, and your recommendation. Send only the link in chat. The user answers in a comment on that row and writes "check F2", or answers in chat. Meanwhile do the work that does not depend on it.
2. **After the yes,** write the answer into every page it affects, yellow with "Updated (date)" and one change log line, and remove the row. Find the project plan by searching Notion for its title, and change only the rows it touches. The yellow goes away at the next update.
3. **A new feature** gets the next free number, and its place in the table shows when it is built. Existing numbers never change. Create its short page in the same step. It gets its own Feature plan and approval before its build. Build it first only if the current feature needs it.
4. Tell the user in one line what changed, with the link, and continue.

## Files to read, after each subfeature
The user reads the code of a subfeature before anything else is built.
1. Add a table at the top of Questions & notes, without reading the page: heading "Files to read: 2.1", columns File, New or Changed, Read or Skim, What it does, Skill, GitHub link. Take the files from the merged diff, and link the changed lines for a changed file. "Read" is for logic: SQL and dbt YAML, scripts, workflows, Terraform. "Skim" is for tests and docs. Leave out generated lock files. Skill names the area (DE, AE, AI, SE) and two to four standard terms that the file really shows.
2. Ask the user to read them, write numbered questions under "Your questions", and write "2.1 done" in the project chat. Save the state under "Claude's notes", resolve the thread and stop.
3. After "2.1 done" a fresh session builds the next subfeature. After the last one it writes the review with `feature-review`. Never write on the review page here.

## When to stop or hand over
- Stop only for "Files to read", a step of the user, a missing approval, a question that needs a yes, or a hand-over. Say what you need and where to answer: "write here", or "this thread is closed, write 2.1 step 4 done in the project chat".
- **Hand over to a fresh session** when the subfeature is finished, when the user has a step that will probably take more than an hour, after about three pull requests, or once the conversation was summarized. A long session pays for its old output on every turn. Never hand over in the middle of a pull request.
- First tick the steps, and write under "Claude's notes" what the next session must know, such as a waiting release. Never only in chat.
- **Nothing to wait for:** in a Claude project, ask the coordinator to start the next thread with the feature page link, the finished steps and the next ones, then resolve this thread. In a terminal, print the link and ask the user to run `/clear` and paste it.
- **A long step of the user:** tell them what to do and resolve the thread. Their message in the project chat starts a new one.
- **A short step,** such as a release approval: keep the thread open for about 50 minutes, then resolve it too. After an hour the saved copy of the conversation expires, and one more message costs more than a fresh start.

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
