---
name: almanac-build
description: Carry out an approved proposal step by step and leave evidence for the reviewer. Use for "build", "implement", "start" or "continue building" a planned work item.
---

# Build

1. Check that `PROGRESS.md` names an approved proposal revision and that you were asked to build. If either is missing, stop.
2. Check the checkout, the branch, uncommitted work and other active sessions. If someone else is using the checkout, stop. Ask before creating a branch unless `createBranch` is allowed.
3. Write small steps in `PROGRESS.md`, each with a result that can be checked.
4. Before each group of steps, check that the plan still matches the code. Files move, and other work lands.
   - If something was only renamed or moved, note it and carry on.
   - If an assumption is false, a list is incomplete, or scope, data ownership or a public contract would change, stop. Record what you found and ask for a decision.
5. Make the change and run the checks that cover it. Record every attempt as evidence, including failures.
6. For a bug, repeat the original steps and show that the result changed.
7. Commit, push and open a pull request only as `permissions` allows. Otherwise show the difference and ask.
8. Fill in the change's row with its target and current head, set it to In review and name the reviewer as the next action.

Fix findings here and leave them open for the reviewer to close. If you change a head that was already reviewed, set the change to Recheck required.
