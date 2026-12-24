---
name: almanac-release
description: Record merges, combined checks, staging and release for a work item, then update the Wiki and close it. Use for "it merged", "it shipped", "update the wiki" or "close this out".
---

# Release and close

You record what happened and check that it is true. Merging, deploying, tracker updates and cleanup each need their own yes.

1. **Merged.** For every change, confirm the target branch and record the revision that landed. If one is missing, the status stays where it is. For several changes, run the combined check on the merged revisions and list all of them.
2. **Verified.** Run the acceptance examples somewhere realistic. High risk needs staging, before release. If merging deploys automatically in this project, do this before the merge.
3. **Released.** Get evidence from production that customers can use it. A merged pull request or a finished deployment is not enough on its own.
4. **Wiki.** If the project has one, then after release update the feature's page to describe how it works now, and add a row to "Changed in" that links to the proposal. Leave reasons and history in `Sprints/`. If customers will notice nothing, write that in the log.
5. **Urgent fix.** Update the Wiki as soon as it is live. Add the back-merge to "Before closing" and leave the item open until it lands.
6. **Clean up.** Follow "Cleaning up" in [WORKFLOW.md](../../../WORKFLOW.md), and ask first.
7. **Closed.** Every item under "Before closing" is done.

If the project has `scripts/almanac_doctor.py`, run it after each status change. It finds claims the record does not support.
