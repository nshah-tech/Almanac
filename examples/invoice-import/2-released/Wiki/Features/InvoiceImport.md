# Invoice import

An accountant uploads a CSV file to create many invoices at once, usually when moving from another system.

## Using it

1. Open **Invoices** and choose **Import**.
2. Pick a CSV file and choose **Start import**.
3. Read the result: how many invoices were created, skipped and failed, with a reason for each row that was not created.

## Rules

- A row whose invoice number already exists in the company is skipped. The existing invoice does not change.
- A row with a missing or impossible value fails. The other rows are still created.
- Imported invoices are not emailed to customers.
- The dashboard total updates as soon as the import ends.

## Limits

- 5,000 rows per file. A larger file is refused and nothing is created.
- CSV only.

## Changed in

| Release | Work item | What changed |
| --- | --- | --- |
| v1.2.0 | [ACME-412](../../Sprints/v1.2.0/ACME-412-InvoiceImport/ACME-412-InvoiceImport.md) | First version |
