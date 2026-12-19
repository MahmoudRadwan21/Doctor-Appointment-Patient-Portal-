import re
import uuid
from datetime import datetime, timedelta

from app import create_app
from models import db
from models.appointment import Appointment
from models.notification import Notification
from models.notification_service import NotificationService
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


def _setup():
    tag = uuid.uuid4().hex[:8]
    conn = db.get_connection()
    try:
        cur = conn.cursor()
        doc_id = User.create(cur, "Dr Notif", f"doc_n_{tag}@test.local", "Password123", "doctor")
        cur.execute("SELECT TOP 1 specialty_id FROM specialties")
        spec_id = cur.fetchone()[0]
        cur.execute("INSERT INTO doctors (user_id, specialty_id) VALUES (?, ?)", (doc_id, spec_id))

        t1 = (datetime.now() + timedelta(hours=4)).replace(microsecond=0)
        t2 = t1 + timedelta(minutes=30)
        cur.execute(
            "INSERT INTO slots (doctor_id, start_time, end_time, status) "
            "OUTPUT INSERTED.slot_id VALUES (?, ?, ?, 'Available')",
            (doc_id, t1, t2),
        )
        slot_id = cur.fetchone()[0]
        conn.commit()

        pat1_id = User.register_patient(
            "Pat Notif 1", f"pat1_n_{tag}@test.local", "Password123", "01055556666",
            datetime(1996, 1, 10).date(), "Male",
        )
        pat2_id = User.register_patient(
            "Pat Notif 2", f"pat2_n_{tag}@test.local", "Password123", "01077778888",
            datetime(1999, 2, 20).date(), "Female",
        )
        return doc_id, pat1_id, pat2_id, slot_id
    finally:
        conn.close()


def _cleanup(user_ids, slot_ids):
    conn = db.get_connection()
    try:
        cur = conn.cursor()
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


def test_visitor_redirected_from_notifications():
    _, client = client_as(None)
    resp = client.get("/notifications")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/login")


def test_notifications_inbox_mark_read_and_reminders():
    doc_id, pat1_id, pat2_id, slot_id = _setup()
    try:
        aid = Appointment.book(pat1_id, slot_id, "In-person", "Checkup", doctor_id=doc_id)
        assert aid > 0

        # Booking publishes appointment_booked to both patient and doctor
        assert Notification.count_unread(pat1_id) >= 1
        assert Notification.count_unread(doc_id) >= 1

        # Upcoming appointment reminder runs once and does not duplicate
        sent_first = NotificationService.send_upcoming_appointment_reminders(hours_ahead=24)
        sent_second = NotificationService.send_upcoming_appointment_reminders(hours_ahead=24)
        assert sent_first >= 1
        assert sent_second == 0

        pat1_notifs = Notification.list_for_user(pat1_id)
        assert any(n.type == "appointment_reminder" for n in pat1_notifs)
        target_id = pat1_notifs[0].notification_id

        # Another user cannot mark pat1's notification as read
        _, pat2_client = client_as(None)
        token_p2 = get_csrf(pat2_client, "/login")
        with pat2_client.session_transaction() as s:
            s["user_id"] = pat2_id
            s["role"] = "patient"
        resp = pat2_client.post(f"/notifications/{target_id}/read", data={"csrf_token": token_p2})
        assert resp.status_code == 403

        # Owner can view inbox, filter unread, mark one read, and mark all read
        _, pat1_client = client_as("patient", pat1_id)
        html = pat1_client.get("/notifications").get_data(as_text=True)
        assert "Notifications" in html
        assert pat1_client.get("/notifications?filter=invalid").status_code == 400

        token_p1 = get_csrf(pat1_client, "/notifications")
        resp = pat1_client.post(
            f"/notifications/{target_id}/read",
            data={"csrf_token": token_p1, "filter": "all"},
        )
        assert resp.status_code == 302

        resp = pat1_client.post("/notifications/read-all", data={"csrf_token": token_p1})
        assert resp.status_code == 302
        assert Notification.count_unread(pat1_id) == 0
    finally:
        _cleanup([doc_id, pat1_id, pat2_id], [slot_id])