---
name: almanac-plan
description: Plan a feature, bug fix, urgent fix or experiment before any code is written. Use for "plan", "propose", "investigate this bug" or "how should we build" requests.
---

# Plan work

The result is a proposal someone can approve. No product code changes.

1. Search `Sprints/`, `TODO.md` and open branches for the same work. If it exists, continue that instead of starting again.
2. Choose the smallest process in [WORKFLOW.md](../../../WORKFLOW.md) that fits. For a small and safe change, say so and stop here.
3. Read the code involved. For a bug, reproduce it or explain why you could not.
4. Copy `Sprints/_proposal-template.md` into the work item's folder and fill it in.
   - Search for everything that reads or calls what will change. Record the search as well as the result.
   - Write acceptance examples with real values. Include one that must be refused.
   - Turn each assumption into something that can be checked.
   - Check `Operations/KNOWN-FAILURE-MODES.md`, if it exists, for this kind of change.
5. Set the risk. Data, money, access, public contracts and anything hard to undo are High.
6. Copy `Sprints/_progress-template.md` to `PROGRESS.md` with status Planning and an owner.
7. Present the outcome, the main risk and the open questions. Ask for approval of this revision.

Record approval only after the owner gives it. For an experiment, agree on the question, the measure and when to stop before running anything.
