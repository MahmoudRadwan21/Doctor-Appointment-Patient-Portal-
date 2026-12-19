JANA BONUS PATCH — FR-23 BILLING

Target branch: bonus/repository-pattern (do not commit to main).

1) Extract this ZIP.
2) In the extracted folder, select the four top-level folders: src, deployment, docs, tests.
3) Upload those folders to the repository root so GitHub keeps the same relative paths.
4) Do not upload the enclosing Jana_Billing_Repository_Patch folder itself.
5) Apply deployment/billing_schema.sql AFTER deployment/schema.sql on the SQL Server database.
6) From the repository root, run: pytest -q tests/test_billing_unit.py
7) The Flask app discovers controller modules automatically, so billing_controller.py is registered by the existing app factory.

Important limitations before merge:
- This patch adds the Billing repository/model/controller/UI and FR-23 documentation.
- It does not yet refactor every pre-existing Model (Appointment, Slot, Doctor, Patient, Rating, Prescription) to remove all direct SQL. That wider 1C refactor still needs review.
- No payment gateway is included; Paid/Unpaid is an administrative status.
- Run the project CI and review the diff before opening/merging a PR.
