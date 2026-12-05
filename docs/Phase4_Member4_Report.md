# Phase 4 – Member 4 Report

Scope: FR-9 Appointment Cancellation, FR-13 Medical History Management, FR-14 Doctor Access to Medical History only.

## MVC mapping
| Requirement | Model | Controller | View |
|---|---|---|---|
| FR-9 | Appointment, AppointmentState, Slot | appointment_controller.py | patient/my_appointments.html, patient/cancel_warning.html |
| FR-13 | MedicalHistory | medical_history_controller.py | patient/medical_history.html |
| FR-14 | MedicalHistory | medical_history_controller.py | doctor/medical_history.html |

## FR-9
Patients cancel only their own bookings; receptionists may cancel on behalf of any patient. Only Scheduled appointments that have not started can be cancelled. Under 24 hours, a warning and explicit confirmation are required. The appointment row is retained and changed to Cancelled; its Booked slot is released to Available in the same SQL transaction. Observer subscribers create notifications for patient and doctor and record an activity log after commit. Existing role and CSRF protections are reused.

## FR-13
Patient can create/update diagnoses, allergies, chronic conditions and notes. Changed saves append a new version; unchanged saves create no row. Previous versions remain untouched and are displayed read-only with editor and timestamp. The patient ID always comes from the authenticated session.

## FR-14
Doctor can view history only when that doctor has a Scheduled or Completed appointment with the patient. Other doctors and other roles are denied. Doctor view is read-only and supports older versions.

## Tests and verification
`tests/test_member4_unit.py` checks appointment State transitions. `tests/test_member4_db.py` covers TC-16, TC-17, TC-18, TC-23 and TC-24 against SQL Server. Existing database tests remain unchanged. SQL Server end-to-end tests require a configured DB created from `deployment/schema.sql`; no database credentials were included in the source archive, so those tests must be run in the team's environment before claiming full runtime verification.

Run: `PYTHONPATH=src pytest -q`
