# Worked example: a handoff in the middle of a review

Acme Billing is a made-up product. Its team is adding CSV import for invoices, which needs one change in the `api` repository and one in `ui`. Short labels such as `A1` and `U2` stand in for commit IDs. Use full commit IDs in real records.

## Try the handoff

Open [the paused progress record](1-paused-in-review/Sprints/v1.2.0/ACME-412-InvoiceImport/PROGRESS.md). Pretend you have just joined and nobody is around to ask. Using only that folder, answer these.

1. What was approved, and what is out of scope?
2. What is wrong, and has it been fixed?
3. Which revision needs a review, and why does the earlier review not cover it?
4. What is the next action, and who takes it?
5. Can customers import invoices yet?

<details>
<summary>Answers</summary>

1. Priya approved revision 2 of the proposal, which covers importing new invoices from CSV. Updating existing invoices, Excel files and scheduled imports are out.
2. Finding R1: the screen counted skipped duplicates as failures. U2 has a fix that passed locally. R1 stays open until the reviewer has seen it work.
3. U2. Lee reviewed U1, and the head moved after that.
4. Lee rechecks R1 on U2 and confirms that CI ran on U2. The earlier CI result was for U1.
5. No. The `api` change is merged, but the screen is not, nothing has been checked in staging, and nothing has been released. The Wiki does not mention import for the same reason.

</details>

## See how it ended

[The finished record](2-released/Sprints/v1.2.0/ACME-412-InvoiceImport/PROGRESS.md) is the same work a week later. The log shows the dates on which it became Merged, Verified, Released and Closed. The [Wiki page](2-released/Wiki/Features/InvoiceImport.md) appears only in this version, because the Wiki describes what customers have.

The doctor checks both folders in this project's own tests, so the example cannot contradict the rules it teaches.
