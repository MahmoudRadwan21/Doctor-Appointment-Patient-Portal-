# Doctor-Appointment-Patient-Portal-

## Member 4 – Phase 4
This contribution implements FR-9, FR-13 and FR-14. See `docs/Phase4_Member4_Report.md` for MVC mapping, behavior, and verification notes. Routes: `GET/POST /appointments/my` (GET) and `POST /appointments/<id>/cancel`; `GET/POST /medical-history/mine`; `GET /medical-history/patient/<patient_id>` for authorized doctors. Existing app blueprint auto-discovery, session roles, global CSRF protection and SQL Server schema are reused.
