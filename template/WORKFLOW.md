# Workflow

The aim is that anyone can continue a piece of work from this repository alone, without the conversation that started it.

## Where facts live

Each fact has one home. Link to it from everywhere else. Projects choose their parts, so skip any folder that yours does not have.

| Question | Home |
| --- | --- |
| What does the product do today? | `Wiki/`, released behavior only |
| What are we changing, and why? | The proposal, `Sprints/<release>/<ID>-<Name>/<ID>-<Name>.md` |
| Where does that work stand right now? | `PROGRESS.md`, next to the proposal |
| What is in this release? | `Sprints/<release>/<release>.md` |
| Why did we make a lasting technical choice? | `Decisions/` |
| What went wrong in production, and how do we run things? | `Operations/` |

Use `Sprints/Unscheduled/` when you do not plan by release. Once a work item is closed its folder is a historical record, so leave it as it is.

## Choose the smallest process that fits

| Kind of work | What to write |
| --- | --- |
| **Small and safe.** A typo, a comment, a link | One row in `Sprints/small-changes.md` |
| **Normal.** Behavior changes and is easy to undo | A short proposal and `PROGRESS.md` |
| **Risky.** Data, money, access, a public contract, or hard to undo | A full proposal reviewed before building, a separate reviewer, and a staging check before release |
| **Urgent fix.** Production is broken | A reproduction, the smallest safe check, release evidence and the back-merge. Note who accepted any skipped check and when it will be revisited |
| **Research.** You do not know yet | A question with a measurable answer, a disposable experiment and someone else's view of the result. "No" is a good result. Shipping the code is a separate decision |

If you review your own work, say so. If a required independent review has not happened, it is pending.

## Stages

`PROGRESS.md` carries one status. Each status is a claim the record has to support.

| Status | It means | Stop and ask when |
| --- | --- | --- |
| **Planning** | The proposal is being written or reviewed | Another plan or owner already exists |
| **Approved** | The owner approved a specific revision of the proposal | |
| **Building** | Someone is making the change | Scope, data ownership or a public contract has to change |
| **In review** | At least one change is with a reviewer | A blocking finding remains after one review and one recheck |
| **Merged** | Every required change is on its target branch and they work together | A required change is missing or went to the wrong branch |
| **Verified** | The merged result passed its checks in a realistic environment | A check is missing, failed or blocked |
| **Released** | Customers have it, and there is production evidence | |
| **Closed** | Nothing is left to do | |

**Blocked** means the next action belongs to someone else. **Withdrawn** means the work stopped, with the reason in the log.

Merged, Verified and Released are three different claims. If the project has a `Wiki/`, update it when the status becomes Released, including for urgent fixes. If customers will notice no difference, write that in the log and leave the Wiki alone.

## Reviews belong to a revision

A review covers the revision the reviewer looked at and nothing else. In `PROGRESS.md`, every change records:

- **Reviewed base** and **Reviewed head**, the two revisions the reviewer compared
- **Current head**, the newest commit that changes anything outside `Sprints/` and `Wiki/`
- **Merged as**, the revision that landed. After a squash this is a new commit

| What happened | What to do |
| --- | --- |
| The head moved | Set the change to `Recheck required`. Review the difference and any open findings |
| Only `Sprints/` or `Wiki/` files changed | The review still stands, and Current head stays the same |
| The target branch moved | Compare it with the reviewed base. Recheck if it touches the same behavior, then record the new base |
| A companion change moved | Run the combined check again, even if this change did not move |
| Several changes have merged | Run one check on the merged revisions together. Name the check `Combined` and list every revision |

Give every finding an ID and keep it. The builder fixes and the reviewer closes. If a finding is still open after one review and one recheck, ask the owner to decide.

## Evidence

A row of evidence names the check, the revision, the environment, the date, the result and where to see it. The result is `passed`, `failed`, `blocked` or `not run`. Add a new row when you run a check again, so earlier attempts stay visible. A local result never counts as CI.

## Several repositories

Keep one `PROGRESS.md` for the whole outcome and add one row per change. Three roles help, and one person can hold more than one.

- The **coordinator** owns `PROGRESS.md`, the order of merges and the combined check.
- A **builder** owns one checkout and the fixes in it.
- A **reviewer** reports findings and does not edit the builder's files.

Use repository names from `almanac.config.json`, never folder paths. Paths differ between machines.

## Pausing and handing over

Before you stop, check that `PROGRESS.md` answers these questions.

1. What was approved, and by whom?
2. Who owns it now?
3. Which revision is current, and which one was reviewed?
4. Which findings and checks are still open?
5. What is the one next action?

Mark anything you could not check as unknown.

## Cleaning up

Before removing a branch, worktree or folder, look for uncommitted files, unpushed commits, nested checkouts and anyone still working there. If you find any, leave it in place and write down where it is.
