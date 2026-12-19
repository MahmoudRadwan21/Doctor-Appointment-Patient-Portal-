# FR-23 — Billing & Invoice Management

## Actors
- Receptionist: creates an invoice for an appointment and records its payment status.
- Patient: views invoices belonging to their account.
- Doctor: can view an invoice associated with their own appointment.

## Inputs
Appointment ID; one or more item descriptions; quantity; unit price; payment status (`Paid` or `Unpaid`).

## Main flow
1. Receptionist selects an existing appointment.
2. The system resolves the patient and doctor from that appointment.
3. The receptionist enters billable items and quantities/prices.
4. The system validates the data and calculates line totals and invoice total.
5. The invoice header and all items are persisted in one transaction.
6. The patient can view the invoice and its payment status.
7. The receptionist can mark it `Paid` or `Unpaid`.

## Rules
- One invoice per appointment; cancelled appointments cannot be invoiced.
- An invoice requires at least one item; quantity must be positive and price non-negative.
- Patients may view only their own invoices.
- Payment status is recorded only; no payment gateway is included.

## Repository Pattern
`Invoice` contains validation and business rules. `InvoiceRepository` contains SQL and transaction handling. The controller has no SQL statements.
