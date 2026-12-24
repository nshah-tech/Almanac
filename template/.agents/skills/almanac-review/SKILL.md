---
name: almanac-review
description: Review a code change against its approved proposal, or recheck it after fixes. Use for "review this change", "verify the implementation", "recheck" or "is this ready to merge".
---

# Review a change

Review with fresh eyes, in a new session or as another person. If you built it, label this a self-check. Report findings and leave the builder's files alone.

1. Read the approved proposal and note the base and head you are comparing. Those exact revisions are what you are reviewing.
2. Read the difference before the builder's notes.
3. For each acceptance example and each affected area, find the evidence. Rows marked not run or blocked are gaps. Results from an older head need a reason to still count.
4. Look for what is missing, such as a caller that was not updated, a failure nobody handles or a check that would pass without the change.
5. Record findings in `PROGRESS.md` with an ID, the head they were raised on, the evidence and whether they block merging.
6. Fill in Reviewed base and Reviewed head. Set the change to Approved if nothing blocks it. Here that means the code passed review. It does not permit a merge.

## Rechecking

1. Compare the head you reviewed with the current one. Review that difference and the open findings.
2. Widen the review only if the difference touches another contract or a new risk. Say why.
3. Check whether the target branch or a companion change moved in a way that matters.
4. Close a finding only after you have seen the fix work.
5. If a finding is still open after one recheck, ask the owner to decide.
