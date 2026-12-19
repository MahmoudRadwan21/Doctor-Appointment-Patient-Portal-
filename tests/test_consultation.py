import re
import uuid
from datetime import datetime, timedelta

from flask import url_for

from app import create_app
from models import db
from models.appointment import Appointment
from models.user import User


def client_as(role, user_id=1):
    app = create_app("testing")
    client = app.test_client()
    if role:
        with client.session_transaction() as s:
            s["user_id"] = user_id
            s["role"] = role
    return app, client


def get_csrf(client, path):
    html = client.get(path).get_data(as_text=True)
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    assert match, f"CSRF token not found in {path}"
    return match.group(1)


def _setup_users_and_slots():
    tag = uuid.uuid4().hex[:8]
    conn = db.get_connection()
    try:
        cur = conn.cursor()
        rec_id = User.create(cur, "Rec Cons", f"rec_c_{tag}@test.local", "Password123", "receptionist")
        doc_id = User.create(cur, "Dr Cons", f"doc_c_{tag}@test.local", "Password123", "doctor")
        cur.execute("SELECT TOP 1 specialty_id FROM specialties")
        spec_id = cur.fetchone()[0]
        cur.execute("INSERT INTO doctors (user_id, specialty_id) VALUES (?, ?)", (doc_id, spec_id))

        t1 = (datetime.now() + timedelta(days=6)).replace(hour=11, minute=0, second=0, microsecond=0)
        t2 = t1 + timedelta(minutes=30)
        t3 = t2 + timedelta(minutes=30)
        cur.execute(
            "INSERT INTO slots (doctor_id, start_time, end_time, status) "
            "OUTPUT INSERTED.slot_id VALUES (?, ?, ?, 'Available')",
            (doc_id, t1, t2),
        )
        slot_online = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO slots (doctor_id, start_time, end_time, status) "
            "OUTPUT INSERTED.slot_id VALUES (?, ?, ?, 'Available')",
            (doc_id, t2, t3),
        )
        slot_inperson = cur.fetchone()[0]
        conn.commit()

        pat1_id = User.register_patient(
            "Patient One", f"pat1_c_{tag}@test.local", "Password123", "01011112222",
            datetime(1997, 3, 15).date(), "Male",
        )
        pat2_id = User.register_patient(
            "Patient Two", f"pat2_c_{tag}@test.local", "Password123", "01033334444",
            datetime(1998, 7, 20).date(), "Female",
        )
        return rec_id, doc_id, pat1_id, pat2_id, slot_online, slot_inperson
    finally:
        conn.close()


def _cleanup(user_ids, slot_ids):
    conn = db.get_connection()
    try:
        cur = conn.cursor()
        for sid in slot_ids:
            cur.execute(
                "DELETE FROM consultation_requests WHERE appointment_id IN "
                "(SELECT appointment_id FROM appointments WHERE slot_id = ?)",
                (sid,),
            )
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


def test_visitor_redirected_from_pending_consultations():
    _, client = client_as(None)
    resp = client.get("/consultations/pending")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")


def test_patient_and_doctor_cannot_view_pending_consultations():
    _, pat = client_as("patient")
    _, doc = client_as("doctor")
    assert pat.get("/consultations/pending").status_code == 403
    assert doc.get("/consultations/pending").status_code == 403


def test_receptionist_can_open_pending_consultations():
    _, rec = client_as("receptionist")
    assert rec.get("/consultations/pending").status_code == 200


def test_tc25_online_consultation_full_flow():
    rec_id, doc_id, pat1_id, pat2_id, slot_online, slot_inperson = _setup_users_and_slots()
    try:
        online_aid = Appointment.book(pat1_id, slot_online, "Online", "Video checkup", doctor_id=doc_id)
        inperson_aid = Appointment.book(pat1_id, slot_inperson, "In-person", "Clinic visit", doctor_id=doc_id)

        app_p1, pat1_client = client_as("patient", pat1_id)
        with app_p1.test_request_context():
            my_appts_url = url_for("appointment.my_appointments")

        token_p1 = get_csrf(pat1_client, my_appts_url)

        # 1) In-person appointment cannot request online consultation
        resp = pat1_client.post(
            "/consultations/request",
            data={"csrf_token": token_p1, "appointment_id": inperson_aid},
        )
        assert resp.status_code == 302
        rows = db.query("SELECT * FROM consultation_requests WHERE appointment_id = ?", (inperson_aid,))
        assert len(rows) == 0

        # 2) Another patient gets 403 (fetch CSRF before setting logged-in session)
        _, pat2_client = client_as(None)
        token_p2 = get_csrf(pat2_client, "/login")
        with pat2_client.session_transaction() as s:
            s["user_id"] = pat2_id
            s["role"] = "patient"
        resp = pat2_client.post(
            "/consultations/request",
            data={"csrf_token": token_p2, "appointment_id": online_aid},
        )
        assert resp.status_code == 403

        # 3) Patient requests online consultation for Online Scheduled appointment
        resp = pat1_client.post(
            "/consultations/request",
            data={"csrf_token": token_p1, "appointment_id": online_aid},
        )
        assert resp.status_code == 302
        reqs = db.query(
            "SELECT request_id, status, meeting_link FROM consultation_requests WHERE appointment_id = ?",
            (online_aid,),
        )
        assert len(reqs) == 1
        assert reqs[0].status == "Pending"
        assert reqs[0].meeting_link is None
        req_id = reqs[0].request_id

        # Notification sent to receptionist
        rec_notifs = db.query(
            "SELECT * FROM notifications WHERE user_id = ? AND type = 'consultation_requested'",
            (rec_id,),
        )
        assert len(rec_notifs) >= 1

        # 4) Duplicate request is rejected gracefully
        resp = pat1_client.post(
            "/consultations/request",
            data={"csrf_token": token_p1, "appointment_id": online_aid},
        )
        assert resp.status_code == 302
        assert len(db.query("SELECT * FROM consultation_requests WHERE appointment_id = ?", (online_aid,))) == 1

        # 5) Receptionist views pending list and generates Jitsi link
        _, rec_client = client_as("receptionist", rec_id)
        pending_html = rec_client.get("/consultations/pending").get_data(as_text=True)
        assert "Patient One" in pending_html
        token_rec = get_csrf(rec_client, "/consultations/pending")

        resp = rec_client.post(
            f"/consultations/{req_id}/set-link",
            data={"csrf_token": token_rec},
        )
        assert resp.status_code == 302

        updated = db.query(
            "SELECT status, meeting_link FROM consultation_requests WHERE request_id = ?",
            (req_id,),
        )[0]
        assert updated.status == "Link Sent"
        assert updated.meeting_link.startswith("https://meet.jit.si/clinic-")

        # 6) Notifications with the link sent to both patient and doctor
        p_notif = db.query(
            "SELECT message FROM notifications WHERE user_id = ? AND type = 'meeting_link_set'",
            (pat1_id,),
        )
        d_notif = db.query(
            "SELECT message FROM notifications WHERE user_id = ? AND type = 'meeting_link_set'",
            (doc_id,),
        )
        assert len(p_notif) == 1 and updated.meeting_link in p_notif[0].message
        assert len(d_notif) == 1 and updated.meeting_link in d_notif[0].message

        # 7) Meeting link visible on both patient and doctor appointment lists
        p_appts = [a for a in Appointment.list_for_patient(pat1_id) if a.appointment_id == online_aid]
        d_appts = [a for a in Appointment.list_for_doctor(doc_id) if a.appointment_id == online_aid]
        assert p_appts[0].meeting_link == updated.meeting_link
        assert d_appts[0].meeting_link == updated.meeting_link

        p_html = pat1_client.get(my_appts_url).get_data(as_text=True)
        assert updated.meeting_link in p_html
    finally:
        _cleanup([rec_id, doc_id, pat1_id, pat2_id], [slot_online, slot_inperson])