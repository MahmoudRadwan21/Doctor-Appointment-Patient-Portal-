# Jana — Bonus Contribution

## Scope
- Repository Pattern for the Billing feature.
- FR-23 Billing & Invoice Management.
- Unit tests for invoice validation and model behavior.
- Class diagram update.

## Implementation
Added `Invoice` model, `InvoiceRepository`, billing controller routes, patient invoice list/detail templates, receptionist invoice-entry template, SQL Server schema script, and unit tests.

## Trade-offs
- Payment state is recorded as Paid/Unpaid; no external payment provider is integrated.
- One invoice per appointment prevents duplicate billing.
- Invoice header and items are written in one transaction to avoid partial invoices.
- SQL Server `OUTPUT INSERTED` is used to match the existing database.

## Verification
Run `pytest tests/test_billing_unit.py` from the project root with the project dependencies installed. Apply `deployment/billing_schema.sql` after `deployment/schema.sql`. This report does not claim successful integration testing until the project's CI confirms it.
