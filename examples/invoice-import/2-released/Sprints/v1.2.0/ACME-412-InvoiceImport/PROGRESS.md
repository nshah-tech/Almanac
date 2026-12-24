<!-- almanac-progress: 1 -->
# Progress: ACME-412 Import invoices from CSV

- **Status**: Closed
- **Owner**: Sam
- **Updated**: 2026-04-23
- **Risk**: High
- **Proposal**: [ACME-412, revision 2](ACME-412-InvoiceImport.md)
- **Approved**: revision 2, by Priya, 2026-04-09
- **Next action**: None

## Changes

| Change | Target | Reviewed base | Reviewed head | Current head | Merged as | State |
| --- | --- | --- | --- | --- | --- | --- |
| api #41 | main | A0 | A1 | A1 | M1 | Merged |
| ui #18 | main | U0 | U2 | U2 | M2 | Merged |

## Steps

- [x] 1. `api` creates valid rows and reports the rest. Done when the four acceptance examples pass.
- [x] 2. `api` sends no email and clears the cached total. Done when both have a test.
- [x] 3. `ui` shows created, skipped and failed. Done when the mixed file reads 3, 2 and 0.
- [x] 4. Merge `ui`, then check both merged revisions together.
- [x] 5. Run the acceptance examples in staging.

## Findings

| ID | Raised on | Finding | Resolution | State |
| --- | --- | --- | --- | --- |
| R1 | U1 | The Import screen counts skipped duplicates as failures, so a normal import looks broken | Fixed in U2 by reading `skipped` separately. Lee rechecked it on 2026-04-17 | Closed |

## Evidence

| Check | Revision | Environment | Date | Result | Evidence |
| --- | --- | --- | --- | --- | --- |
| CI api | A1 | CI | 2026-04-14 | passed | api run 903 |
| CI ui | U1 | CI | 2026-04-15 | passed | ui run 377 |
| Mixed file in the Import screen | U1 | local | 2026-04-15 | failed | 3 created, 0 skipped, 2 failed. This is R1 |
| Mixed file in the Import screen | U2 | local | 2026-04-16 | passed | 3 created, 2 skipped, 0 failed |
| CI ui | U2 | CI | 2026-04-16 | passed | ui run 381 |
| Combined | M1 and M2 | staging | 2026-04-20 | passed | Mixed file through the screen: 3 created, 2 skipped, 0 failed |
| Acceptance examples | M1 and M2 | staging | 2026-04-20 | passed | All four, with a second company present. No emails sent |
| Import is available | v1.2.0 | production | 2026-04-22 | passed | Imported three rows in our own test company |

## Before closing

- [x] Wiki page for invoice import, after release
- [x] Remove the `ui` worktree. It had no uncommitted files

## Log

- 2026-04-07: Started.
- 2026-04-09: Priya approved revision 2.
- 2026-04-10: The search showed that the monthly billing job also uses `createInvoice`. The job stays as it is.
- 2026-04-14: api #41 reviewed on A1 by Lee and squash merged as M1.
- 2026-04-15: Lee reviewed ui #18 on U1 and raised R1.
- 2026-04-16: Sam pushed U2 with the fix and stopped here. Customers cannot import yet, because the screen is not merged or released.
- 2026-04-17: Lee closed R1 on U2 after CI passed. Priya approved the merge, and ui #18 was squash merged as M2.
- 2026-04-20: Status Merged, then Verified. The combined check and all acceptance examples passed in staging.
- 2026-04-22: Status Released. v1.2.0 went out, and an import worked in production.
- 2026-04-23: Wiki updated, worktree removed with Sam's approval, status Closed.
