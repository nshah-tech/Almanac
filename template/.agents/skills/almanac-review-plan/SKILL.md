---
name: almanac-review-plan
description: Review a proposal before building starts and report what could go wrong. Use for "review this plan", "review the proposal" or "is this ready to build".
---

# Review a plan

You are looking for what the author missed. Do not edit the proposal.

1. Read the proposal and note its revision. Read the code it names, and repeat its searches yourself.
2. Ask:
   - Is the outcome clear, and is anything here not needed for it?
   - What reads or calls this that the proposal does not mention?
   - What happens to data that already exists?
   - What happens on failure, on a second attempt and with two people at once?
   - Who could see or change something they should not?
   - Do the acceptance examples prove the outcome? Is there one that must fail?
   - Can it be undone?
   - Has this kind of change failed before?
3. Write each problem as a finding in `PROGRESS.md`, with an ID, the proposal revision, the evidence and what would settle it. Say which ones block building.
4. Give a verdict of ready, ready with notes or not ready. State what you checked and what you did not.

A verdict of ready is advice to the owner. Leave the status and the approval as they are.
