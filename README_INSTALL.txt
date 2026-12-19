FR-23 BILLING & INVOICE MANAGEMENT

Implementation:
- Invoice model: src/models/invoice.py
- Invoice repository: src/repositories/invoice_repository.py
- Billing controller: src/controllers/receptionist/billing_controller.py
- Templates: src/templates/patient/ and src/templates/receptionist/
- Unit tests: tests/test_billing_unit.py
- Database schema: deployment/billing_schema.sql
- Documentation: docs/

Database setup:
Apply deployment/schema.sql first, then deployment/billing_schema.sql.

Testing:
Run: pytest -q tests/test_billing_unit.py

Payment:
The system records Paid/Unpaid status only.
No online payment gateway is included.

Important:
Review imports, Blueprint registration, database schema,
and CI results before merging Pull Request #33.
