"""End-to-end Flask test_client() integration tests.

Covers the main HTTP flows and error paths across:
  - prescription_controller
  - follow_up_controller
  - admin_staff_controller
  - doctor_search_controller
  - schedule_controller
  - rating_controller
"""
import uuid
from datetime import date, datetime, time, timedelta

import pytest

from app import create_app
from models import db


def _insert_id(sql, params=()):
    conn = db.get_connection()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        new_id = cur.fetchone()[0]
        conn.commit()
        return int(new_id)
    finally:
        conn.close()


def _delete_in(table, col, ids):
    if not ids:
        return
    placeholders = ",".join("?" for _ in ids)
    db.execute(f"DELETE FROM {table} WHERE {col} IN ({placeholders})", tuple(ids))


def _login(client, user_id, role, lang="en"):
    token = "csrf-" + uuid.uuid4().hex
    with client.session_transaction() as sess:
        sess.clear()
        sess["user_id"] = user_id
        sess["role"] = role
        sess["lang"] = lang
        sess["csrf_token"] = token
    return token


@pytest.fixture
def app():
    return create_app("testing")


@pytest.fixture
def client(app):
    with app.test_client() as test_client:
        yield test_client


@pytest.fixture
def env_data():
    tag = "int" + uuid.uuid4().hex[:10]
    specialty_id = _insert_id(
        "INSERT INTO specialties (name_en, name_ar) OUTPUT INSERTED.specialty_id VALUES (?, ?)",
        (f"Spec {tag}", f"تخصص {tag}"),
    )

    def make_user(role, label):
        return _insert_id(
            "INSERT INTO users (full_name, email, password_hash, role) "
            "OUTPUT INSERTED.user_id VALUES (?, ?, 'x', ?)",
            (f"{label} {tag}", f"{tag}_{label}@test.local", role),
        )

    admin_id = make_user("admin", "admin")
    doctor_id = make_user("doctor", "doc1")
    other_doctor_id = make_user("doctor", "doc2")
    patient_id = make_user("patient", "pat1")
    other_patient_id = make_user("patient", "pat2")

    for doc_id in (doctor_id, other_doctor_id):
        db.execute(
            "INSERT INTO doctors (user_id, specialty_id, bio) VALUES (?, ?, ?)",
            (doc_id, specialty_id, "Integration test doctor"),
        )
    for pat_id in (patient_id, other_patient_id):
        db.execute(
            "INSERT INTO patients (user_id, date_of_birth, gender, consent_at) "
            "VALUES (?, '1995-05-05', 'Male', SYSDATETIME())",
            (pat_id,),
        )

    appt_day = date.today() + timedelta(days=45)
    slot_id = _insert_id(
        "INSERT INTO slots (doctor_id, start_time, end_time, status) "
        "OUTPUT INSERTED.slot_id VALUES (?, ?, ?, 'Booked')",
        (doctor_id, datetime.combine(appt_day, time(10, 0)), datetime.combine(appt_day, time(10, 30))),
    )
    appt_id = _insert_id(
        "INSERT INTO appointments (patient_id, slot_id, type, reason, status) "
        "OUTPUT INSERTED.appointment_id VALUES (?, ?, 'In-person', 'Routine check', 'Completed')",
        (patient_id, slot_id),
    )

    db.execute(
        "INSERT INTO medical_history_versions "
        "(patient_id, version_no, diagnoses, allergies, chronic_conditions, notes, updated_by) "
        "VALUES (?, 1, 'None', 'Penicillin, Aspirin', 'None', 'Seeded for test', ?)",
        (patient_id, doctor_id),
    )

    yield {
        "tag": tag,
        "specialty_id": specialty_id,
        "admin_id": admin_id,
        "doctor_id": doctor_id,
        "other_doctor_id": other_doctor_id,
        "patient_id": patient_id,
        "other_patient_id": other_patient_id,
        "slot_id": slot_id,
        "appt_id": appt_id,
        "appt_day": appt_day,
    }

    # Strict FK child-to-parent cleanup (includes any staff created via /admin/staff/new)
    user_rows = db.query("SELECT user_id FROM users WHERE email LIKE ?", (f"{tag}%",))
    user_ids = [int(r.user_id) for r in user_rows]
    doc_ids = [doctor_id, other_doctor_id]
    pat_ids = [patient_id, other_patient_id]

    slot_rows = db.query(
        f"SELECT slot_id FROM slots WHERE doctor_id IN ({','.join('?' for _ in doc_ids)})",
        tuple(doc_ids),
    )
    slot_ids = [int(r.slot_id) for r in slot_rows]

    appt_ids = [appt_id]
    if slot_ids:
        ph = ",".join("?" for _ in slot_ids)
        appt_rows = db.query(
            f"SELECT appointment_id FROM appointments WHERE slot_id IN ({ph}) OR patient_id IN (?, ?)",
            tuple(slot_ids) + (patient_id, other_patient_id),
        )
        appt_ids = list({appt_id} | {int(r.appointment_id) for r in appt_rows})

    if appt_ids:
        ph = ",".join("?" for _ in appt_ids)
        rx_rows = db.query(
            f"SELECT prescription_id FROM prescriptions WHERE appointment_id IN ({ph})",
            tuple(appt_ids),
        )
        rx_ids = [int(r.prescription_id) for r in rx_rows]
        _delete_in("prescription_items", "prescription_id", rx_ids)
        _delete_in("prescriptions", "prescription_id", rx_ids)

        fu_rows = db.query(
            f"SELECT follow_up_id FROM follow_ups WHERE appointment_id IN ({ph})",
            tuple(appt_ids),
        )
        fu_ids = [int(r.follow_up_id) for r in fu_rows]
        _delete_in("follow_up_reports", "follow_up_id", fu_ids)
        _delete_in("follow_ups", "follow_up_id", fu_ids)

        _delete_in("ratings", "appointment_id", appt_ids)
        _delete_in("consultation_requests", "appointment_id", appt_ids)
        _delete_in("appointments", "appointment_id", appt_ids)

    _delete_in("slots", "slot_id", slot_ids)
    _delete_in("medical_history_versions", "patient_id", pat_ids)
    _delete_in("notifications", "user_id", user_ids)
    _delete_in("activity_logs", "user_id", user_ids)
    _delete_in("password_reset_tokens", "user_id", user_ids)
    _delete_in("doctors", "user_id", user_ids)
    _delete_in("patients", "user_id", pat_ids)
    _delete_in("users", "user_id", user_ids)
    db.execute("DELETE FROM specialties WHERE specialty_id = ?", (specialty_id,))


def test_prescription_routes_end_to_end(client, env_data):
    appt_id = env_data["appt_id"]

    # Wrong doctor -> 403; missing appointment -> 404
    _login(client, env_data["other_doctor_id"], "doctor")
    assert client.get(f"/doctor/appointments/{appt_id}/prescription").status_code == 403
    assert client.get("/doctor/appointments/99999999/prescription").status_code == 404

    # Owner doctor GET form
    token = _login(client, env_data["doctor_id"], "doctor")
    assert client.get(f"/doctor/appointments/{appt_id}/prescription").status_code == 200

    # Empty items -> PrescriptionError (400)
    resp = client.post(
        f"/doctor/appointments/{appt_id}/prescription",
        data={
            "drug_name": ["   "],
            "dosage": ["   "],
            "frequency": ["   "],
            "duration": ["   "],
            "notes": "empty test",
            "csrf_token": token,
        },
    )
    assert resp.status_code == 400

    # Allergy warning without confirmation -> 200 with warning
    resp = client.post(
        f"/doctor/appointments/{appt_id}/prescription",
        data={
            "drug_name": ["Penicillin"],
            "dosage": ["500mg"],
            "frequency": ["Twice daily"],
            "duration": ["5 days"],
            "notes": "Check allergy",
            "csrf_token": token,
        },
    )
    assert resp.status_code == 200

    # Confirmed allergy override -> 302 redirect to /prescriptions/<id>
    resp = client.post(
        f"/doctor/appointments/{appt_id}/prescription",
        data={
            "drug_name": ["Penicillin"],
            "dosage": ["500mg"],
            "frequency": ["Twice daily"],
            "duration": ["5 days"],
            "notes": "Override confirmed",
            "confirm_allergy": "true",
            "csrf_token": token,
        },
    )
    assert resp.status_code == 302
    assert "/prescriptions/" in resp.headers["Location"]
    rx_id = int(resp.headers["Location"].rstrip("/").split("/")[-1])

    # Doctor can view issued prescription
    assert client.get(f"/prescriptions/{rx_id}").status_code == 200

    # Patient can list and view own; missing -> 404
    _login(client, env_data["patient_id"], "patient")
    assert client.get("/prescriptions").status_code == 200
    assert client.get(f"/prescriptions/{rx_id}").status_code == 200
    assert client.get("/prescriptions/99999999").status_code == 404

    # Other patient -> 403
    _login(client, env_data["other_patient_id"], "patient")
    assert client.get(f"/prescriptions/{rx_id}").status_code == 403


def test_follow_up_routes_end_to_end(client, env_data):
    appt_id = env_data["appt_id"]
    past_day = (date.today() - timedelta(days=1)).isoformat()
    due_day = (date.today() + timedelta(days=7)).isoformat()

    # Doctor schedule error paths
    other_doc_token = _login(client, env_data["other_doctor_id"], "doctor")
    assert client.post(
        f"/follow-ups/{appt_id}/schedule",
        data={"due_date": due_day, "instructions": "Test", "csrf_token": other_doc_token},
    ).status_code == 403
    assert client.post(
        "/follow-ups/99999999/schedule",
        data={"due_date": due_day, "instructions": "Test", "csrf_token": other_doc_token},
    ).status_code == 404

    doc_token = _login(client, env_data["doctor_id"], "doctor")
    assert client.get("/follow-ups/doctor").status_code == 200

    # Past date triggers ValueError -> 302 redirect back to doctor_list
    resp = client.post(
        f"/follow-ups/{appt_id}/schedule",
        data={"due_date": past_day, "instructions": "Past date", "csrf_token": doc_token},
    )
    assert resp.status_code == 302

    # Valid schedule -> creates Pending follow-up
    resp = client.post(
        f"/follow-ups/{appt_id}/schedule",
        data={"due_date": due_day, "instructions": "Monitor BP daily", "csrf_token": doc_token},
    )
    assert resp.status_code == 302
    fu_id = int(db.query("SELECT follow_up_id FROM follow_ups WHERE appointment_id = ?", (appt_id,))[0].follow_up_id)

    # Patient report error paths and valid submission
    other_pat_token = _login(client, env_data["other_patient_id"], "patient")
    assert client.post(
        f"/follow-ups/{fu_id}/report",
        data={"symptoms": "None", "csrf_token": other_pat_token},
    ).status_code == 403
    assert client.post(
        "/follow-ups/99999999/report",
        data={"symptoms": "None", "csrf_token": other_pat_token},
    ).status_code == 404

    pat_token = _login(client, env_data["patient_id"], "patient")
    assert client.get("/follow-ups/mine").status_code == 200
    assert client.post(
        f"/follow-ups/{fu_id}/report",
        data={"symptoms": "   ", "csrf_token": pat_token},
    ).status_code == 302
    assert client.post(
        f"/follow-ups/{fu_id}/report",
        data={"symptoms": "Mild headache for two days", "csrf_token": pat_token},
    ).status_code == 302

    # Doctor review error paths and valid submission
    other_doc_token = _login(client, env_data["other_doctor_id"], "doctor")
    assert client.post(
        f"/follow-ups/{fu_id}/review",
        data={"response": "OK", "csrf_token": other_doc_token},
    ).status_code == 403
    assert client.post(
        "/follow-ups/99999999/review",
        data={"response": "OK", "csrf_token": other_doc_token},
    ).status_code == 404

    doc_token = _login(client, env_data["doctor_id"], "doctor")
    assert client.post(
        f"/follow-ups/{fu_id}/review",
        data={"response": "   ", "csrf_token": doc_token},
    ).status_code == 302
    assert client.post(
        f"/follow-ups/{fu_id}/review",
        data={"response": "Rest and stay hydrated", "csrf_token": doc_token},
    ).status_code == 302

    status = db.query("SELECT status FROM follow_ups WHERE follow_up_id = ?", (fu_id,))[0].status
    assert status == "Reviewed"
    assert client.get("/follow-ups/doctor").status_code == 200


def test_admin_routes_end_to_end(client, env_data):
    admin_id = env_data["admin_id"]
    locked_user_id = env_data["patient_id"]
    tag = env_data["tag"]

    # Seed formula-injection log entry and temporarily lock patient account
    db.execute(
        "INSERT INTO activity_logs (user_id, action, details) VALUES (?, 'test_event', ?)",
        (admin_id, "=CMD|'calc'!A0"),
    )
    db.execute(
        "UPDATE users SET failed_attempts = 5, locked_until = DATEADD(hour, 1, SYSDATETIME()) WHERE user_id = ?",
        (locked_user_id,),
    )

    token = _login(client, admin_id, "admin")

    # Dashboard (valid/invalid/missing dates exercise parse_day branches)
    assert client.get("/admin/dashboard").status_code == 200
    assert client.get("/admin/dashboard?start=2020-01-01&end=not-a-date").status_code == 200

    # Export CSV logs (exercises safe_cell neutralization)
    resp = client.get("/admin/logs/export?start=2020-01-01&end=2030-12-31")
    assert resp.status_code == 200
    assert resp.content_type.startswith("text/csv")
    assert b"'=CMD|" in resp.data

    # Unlock locked user
    resp = client.post(f"/admin/users/{locked_user_id}/unlock", data={"csrf_token": token})
    assert resp.status_code == 302
    row = db.query("SELECT failed_attempts, locked_until FROM users WHERE user_id = ?", (locked_user_id,))[0]
    assert row.failed_attempts == 0
    assert row.locked_until is None

    # Create staff GET, invalid POST (400), and valid doctor POST (302)
    assert client.get("/admin/staff/new").status_code == 200
    resp = client.post(
        "/admin/staff/new",
        data={"full_name": "", "email": "bad-email", "role": "doctor", "csrf_token": token},
    )
    assert resp.status_code == 400

    new_email = f"{tag}_newdoc@test.local"
    resp = client.post(
        "/admin/staff/new",
        data={
            "full_name": f"Dr. New {tag}",
            "email": new_email,
            "role": "doctor",
            "specialty_id": str(env_data["specialty_id"]),
            "bio": "Created via integration test",
            "csrf_token": token,
        },
    )
    assert resp.status_code == 302
    assert db.query("SELECT 1 AS ok FROM users WHERE email = ?", (new_email,))


def test_doctor_search_routes_end_to_end(client, env_data):
    _login(client, env_data["patient_id"], "patient")

    assert client.get("/doctors").status_code == 200
    assert client.get("/doctors?specialty_id=99999999").status_code == 200

    resp = client.get(f"/doctors?specialty_id={env_data['specialty_id']}")
    assert resp.status_code == 200
    assert env_data["tag"].encode() in resp.data

    assert client.get("/doctors/99999999").status_code == 404
    assert client.get(f"/doctors/{env_data['doctor_id']}").status_code == 200
    assert client.get(f"/doctors/{env_data['doctor_id']}?date={env_data['appt_day'].isoformat()}").status_code == 200


def test_schedule_routes_end_to_end(client, env_data):
    gen_day = date.today() + timedelta(days=46)
    gen_day_str = gen_day.isoformat()

    doc_token = _login(client, env_data["doctor_id"], "doctor")
    assert client.get("/doctor/schedule/").status_code == 200
    assert client.get(f"/doctor/schedule/?date={gen_day_str}").status_code == 200

    # Invalid date triggers ValueError flash -> 302
    assert client.post(
        "/doctor/schedule/generate",
        data={"date": "bad-date", "start": "09:00", "end": "10:00", "csrf_token": doc_token},
    ).status_code == 302

    # Valid slot generation
    assert client.post(
        "/doctor/schedule/generate",
        data={"date": gen_day_str, "start": "09:00", "end": "10:00", "csrf_token": doc_token},
    ).status_code == 302
    slot_rows = db.query(
        "SELECT slot_id FROM slots WHERE doctor_id = ? AND CAST(start_time AS DATE) = ?",
        (env_data["doctor_id"], gen_day_str),
    )
    assert slot_rows
    new_slot_id = int(slot_rows[0].slot_id)

    # Another doctor cannot block it
    other_token = _login(client, env_data["other_doctor_id"], "doctor")
    assert client.post(
        f"/doctor/schedule/{new_slot_id}/block",
        data={"date": gen_day_str, "csrf_token": other_token},
    ).status_code == 302

    # Owner blocks then releases
    doc_token = _login(client, env_data["doctor_id"], "doctor")
    assert client.post(
        f"/doctor/schedule/{new_slot_id}/block",
        data={"date": gen_day_str, "csrf_token": doc_token},
    ).status_code == 302
    assert db.query("SELECT status FROM slots WHERE slot_id = ?", (new_slot_id,))[0].status == "Blocked"

    assert client.post(
        f"/doctor/schedule/{new_slot_id}/release",
        data={"date": gen_day_str, "csrf_token": doc_token},
    ).status_code == 302
    assert db.query("SELECT status FROM slots WHERE slot_id = ?", (new_slot_id,))[0].status == "Available"


def test_rating_routes_end_to_end(client, env_data):
    appt_id = env_data["appt_id"]

    other_token = _login(client, env_data["other_patient_id"], "patient")
    assert client.post(
        f"/ratings/{appt_id}",
        data={"score": "5", "comment": "Not mine", "csrf_token": other_token},
    ).status_code == 403
    assert client.post(
        "/ratings/99999999",
        data={"score": "5", "comment": "Missing", "csrf_token": other_token},
    ).status_code == 404

    pat_token = _login(client, env_data["patient_id"], "patient")
    assert client.get("/ratings").status_code == 200

    # Invalid score -> RatingError flash (302)
    assert client.post(
        f"/ratings/{appt_id}",
        data={"score": "invalid", "comment": "Bad", "csrf_token": pat_token},
    ).status_code == 302

    # Valid rating
    assert client.post(
        f"/ratings/{appt_id}",
        data={"score": "5", "comment": "Excellent consultation!", "csrf_token": pat_token},
    ).status_code == 302

    # Duplicate rating -> RatingError flash (302)
    assert client.post(
        f"/ratings/{appt_id}",
        data={"score": "4", "comment": "Duplicate", "csrf_token": pat_token},
    ).status_code == 302

    resp = client.get("/ratings")
    assert resp.status_code == 200
    assert b"Excellent consultation!" in resp.data
