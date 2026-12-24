# ACME-412: Import invoices from CSV

- **Revision**: 2
- **Date**: 2026-04-09
- **Author**: Sam
- **Risk**: High. It creates billing records in bulk, and there is no bulk delete.

## Outcome

An accountant can upload a CSV of open invoices and see how many were created, how many were skipped and why.

## Out of scope

- Updating invoices that already exist
- Excel files
- Scheduled imports

## Today

Invoices are typed in one at a time through the New invoice form, which calls `createInvoice` in `api`. That function also emails the customer.

## Change

- `api` accepts a CSV, creates the valid rows and returns the number created, skipped and failed, with a reason for each row that was not created.
- `ui` adds an Import screen that shows the three numbers and the reasons.
- A row whose invoice number already exists is **skipped**. That is an expected result, not a failure.
- The New invoice form behaves as before.

`api` has to merge first, because `ui` depends on the new response.

## What else this touches

Found by searching both repositories for `createInvoice` and for readers of the `invoices` table.

| Affected | How it could break | What we will do | How we will know |
| --- | --- | --- | --- |
| Customer email | One email for every imported row | Create invoices without the email step | Import 50 rows and count zero emails |
| Tenant separation | The import runs outside a web request, so the usual tenant filter is missing | Pass the tenant explicitly to every query | Import a number that another tenant already uses, and it is created |
| Dashboard totals | Totals are cached for 15 minutes | Clear the tenant's cached total after an import | The new total shows straight away |

## Acceptance examples

| Given | When | Then |
| --- | --- | --- |
| Three valid rows and two whose numbers already exist | The file is imported | 3 created, 2 skipped, 0 failed |
| The same file | It is imported again | 0 created, 5 skipped, 0 failed |
| One row with the date `2026-02-31` | The file is imported | 0 created, 0 skipped, 1 failed, with the row number and reason |
| A file with 5,001 rows | It is uploaded | It is refused and nothing is created |

## Undoing it

Hide the Import screen with its setting. Invoices already imported stay, and can be found by their source, `import`.

## Assumptions and open questions

| Statement | How to check it | Answer |
| --- | --- | --- |
| Only the form calls `createInvoice` | Search `api` for `createInvoice` | False. The monthly billing job calls it too and needs the email, so its behavior stays the same |
| 5,000 rows is enough | Ask support for the largest file they have seen | Yes, the largest was 2,400 |

## Revisions

| Revision | Date | What changed |
| --- | --- | --- |
| 1 | 2026-04-07 | First version |
| 2 | 2026-04-09 | Added tenant separation and the repeat import example after review |
