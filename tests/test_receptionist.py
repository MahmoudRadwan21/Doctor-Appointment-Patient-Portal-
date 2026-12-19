import re
import uuid
from datetime import datetime, timedelta

from app import create_app
from models import db
from models.appointment import Appointment
from models.patient import Patient
from models.user import User


def client_as(role):
    client = create_app("testing").test_client()
    if role:
        with client.session_transaction() as s:
            s["user_id"] = 1
            s["role"] = role
    return client


def get_csrf(client, path="/reception/book"):
    html = client.get(path).get_data(as_text=True)
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    assert match, "CSRF token not found in page"
    return match.group(1)


def _setup_staff_and_slots():
    tag = uuid.uuid4().hex[:8]
    conn = db.get_connection()
    try:
        cur = conn.cursor()
        rec_id = User.create(cur, "Test Rec", f"rec_{tag}@test.local", "Password123", "receptionist")
        doc_id = User.create(cur, "Dr Test", f"doc_{tag}@test.local", "Password123", "doctor")
        cur.execute("SELECT TOP 1 specialty_id FROM specialties")
        spec_id = cur.fetchone()[0]
        cur.execute("INSERT INTO doctors (user_id, specialty_id) VALUES (?, ?)", (doc_id, spec_id))
        t1 = (datetime.now() + timedelta(days=5)).replace(hour=10, minute=0, second=0, microsecond=0)
        t2 = t1 + timedelta(minutes=30)
        t3 = t2 + timedelta(minutes=30)
        cur.execute(
            "INSERT INTO slots (doctor_id, start_time, end_time, status) "
            "OUTPUT INSERTED.slot_id VALUES (?, ?, ?, 'Available')",
            (doc_id, t1, t2),
        )
        slot1 = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO slots (doctor_id, start_time, end_time, status) "
            "OUTPUT INSERTED.slot_id VALUES (?, ?, ?, 'Available')",
            (doc_id, t2, t3),
        )
        slot2 = cur.fetchone()[0]
        conn.commit()
        return tag, rec_id, doc_id, slot1, slot2
    finally:
        conn.close()


def _cleanup(user_ids, slot_ids):
    conn = db.get_connection()
    try:
        cur = conn.cursor()
        for uid in user_ids:
            cur.execute("DELETE FROM appointments WHERE patient_id = ?", (uid,))
        for sid in slot_ids:
            cur.execute("DELETE FROM appointments WHERE slot_id = ?", (sid,))
            cur.execute("DELETE FROM slots WHERE slot_id = ?", (sid,))
        for uid in user_ids:
            cur.execute("DELETE FROM notifications WHERE user_id = ?", (uid,))
            cur.execute("DELETE FROM activity_logs WHERE user_id = ?", (uid,))
            cur.execute("DELETE FROM doctors WHERE user_id = ?", (uid,))
            cur.execute("DELETE FROM patients WHERE user_id = ?", (uid,))
            cur.execute("DELETE FROM users WHERE user_id = ?", (uid,))
        conn.commit()
    finally:
        conn.close()


def test_patient_cannot_open_reception_page():
    assert client_as("patient").get("/reception/appointments").status_code == 403


def test_visitor_is_redirected_to_login():
    response = client_as(None).get("/reception/appointments")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_receptionist_can_open_reception_page():
    assert client_as("receptionist").get("/reception/appointments").status_code == 200


def test_unknown_status_filter_is_rejected():
    response = client_as("receptionist").get("/reception/appointments?status=Hacked")
    assert response.status_code == 400


def test_patient_cannot_open_book_page():
    assert client_as("patient").get("/reception/book").status_code == 403


def test_receptionist_can_open_book_page():
    assert client_as("receptionist").get("/reception/book").status_code == 200


def test_book_page_with_unknown_patient_still_renders():
    response = client_as("receptionist").get("/reception/book?patient_id=999999999")
    assert response.status_code == 200


def test_patient_cannot_open_reschedule_page():
    assert client_as("patient").get("/reception/appointments/1/reschedule").status_code == 403


def test_reschedule_page_for_unknown_appointment_is_404():
    response = client_as("receptionist").get("/reception/appointments/999999999/reschedule")
    assert response.status_code == 404


def test_tc22_register_walkin_book_reschedule_and_tc18_cancel():
    tag, rec_id, doc_id, slot1, slot2 = _setup_staff_and_slots()
    patient_email = f"walkin_{tag}@test.local"
    patient_id = None
    try:
        client = create_app("testing").test_client()
        with client.session_transaction() as s:
            s["user_id"] = rec_id
            s["role"] = "receptionist"

        token = get_csrf(client)
        # 1) TC-22: Register walk-in patient without an account
        resp = client.post(
            "/reception/register-patient",
            data={
                "csrf_token": token,
                "full_name": "Walkin Patient",
                "email": patient_email,
                "phone": "01012345678",
                "date_of_birth": "1998-05-10",
                "gender": "Male",
                "consent": "on",
            },
        )
        assert resp.status_code == 302
        user = User.find_by_email(patient_email)
        assert user is not None
        assert bool(user.must_change_password) is True
        patient_id = user.user_id

        # 2) Book slot1 on behalf of the newly registered patient
        resp = client.post(
            "/reception/book",
            data={
                "csrf_token": token,
                "patient_id": patient_id,
                "doctor_id": doc_id,
                "slot_id": slot1,
                "type": "In-person",
                "reason": "Phone booking",
            },
        )
        assert resp.status_code == 302
        appts = Appointment.list_all(doctor_id=doc_id)
        assert len(appts) == 1
        assert appts[0].status == "Scheduled"
        assert appts[0].no_show_count == 0
        aid = appts[0].appointment_id

        # 3) Reschedule from slot1 to slot2
        resp = client.post(
            f"/reception/appointments/{aid}/reschedule",
            data={"csrf_token": token, "slot_id": slot2},
        )
        assert resp.status_code == 302
        s1_status = db.query("SELECT status FROM slots WHERE slot_id = ?", (slot1,))[0].status
        s2_status = db.query("SELECT status FROM slots WHERE slot_id = ?", (slot2,))[0].status
        assert s1_status == "Available"
        assert s2_status == "Booked"

        # 4) TC-18: Receptionist cancels any patient's appointment
        resp = client.post(
            f"/appointments/{aid}/cancel",
            data={"csrf_token": token, "confirmed": "true"},
        )
        assert resp.status_code == 302
        status = db.query("SELECT status FROM appointments WHERE appointment_id = ?", (aid,))[0].status
        s2_after = db.query("SELECT status FROM slots WHERE slot_id = ?", (slot2,))[0].status
        assert status == "Cancelled"
        assert s2_after == "Available"
        assert Patient.find_by_id(patient_id).no_show_count == 0
    finally:
        ids = [rec_id, doc_id] + ([patient_id] if patient_id else [])
        _cleanup(ids, [slot1, slot2])