from datetime import datetime, timedelta
from email.message import EmailMessage
import os
import smtplib

from flask import current_app, has_app_context

from models import db


class NotificationService:
    @staticmethod
    def _smtp_settings():
        if has_app_context():
            if current_app.config.get("TESTING") or not current_app.config.get("MAIL_ENABLED", False):
                return None
            host = current_app.config.get("MAIL_HOST", "")
            port = int(current_app.config.get("MAIL_PORT", 587))
            username = current_app.config.get("MAIL_USERNAME", "")
            password = current_app.config.get("MAIL_PASSWORD", "")
            sender = current_app.config.get("MAIL_FROM", "noreply@clinicportal.local")
            use_tls = bool(current_app.config.get("MAIL_USE_TLS", True))
        else:
            if os.getenv("MAIL_ENABLED", "false").lower() != "true":
                return None
            host = os.getenv("MAIL_HOST", "")
            port = int(os.getenv("MAIL_PORT", "587"))
            username = os.getenv("MAIL_USERNAME", "")
            password = os.getenv("MAIL_PASSWORD", "")
            sender = os.getenv("MAIL_FROM", "noreply@clinicportal.local")
            use_tls = os.getenv("MAIL_USE_TLS", "true").lower() == "true"

        if not host:
            return None
        return {
            "host": host,
            "port": port,
            "username": username,
            "password": password,
            "sender": sender,
            "use_tls": use_tls,
        }

    @staticmethod
    def _send_email_if_enabled(user_id, subject, body):
        settings = NotificationService._smtp_settings()
        if settings is None:
            return False

        rows = db.query("SELECT email FROM users WHERE user_id = ?", (user_id,))
        if not rows or not rows[0].email:
            return False

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings["sender"]
        msg["To"] = rows[0].email
        msg.set_content(body)

        try:
            with smtplib.SMTP(settings["host"], settings["port"], timeout=10) as server:
                if settings["use_tls"]:
                    server.starttls()
                if settings["username"]:
                    server.login(settings["username"], settings["password"])
                server.send_message(msg)
            return True
        except Exception:
            return False

    @staticmethod
    def _notify(user_id, notif_type, message, subject="Clinic Portal Notification"):
        db.execute(
            "INSERT INTO notifications (user_id, type, message) VALUES (?, ?, ?)",
            (user_id, notif_type[:30], message[:500]),
        )
        NotificationService._send_email_if_enabled(user_id, subject, message)

    @staticmethod
    def appointment_booked(payload):
        when = payload["start_time"].strftime("%Y-%m-%d %H:%M")
        message = (
            f"Appointment #{payload['appointment_id']} ({payload['type']}) "
            f"is confirmed for {when}."
        )
        for uid in (payload["patient_id"], payload["doctor_id"]):
            NotificationService._notify(
                uid, "appointment_booked", message, subject="Appointment Confirmed"
            )

    @staticmethod
    def appointment_cancelled(payload):
        message = f"Appointment #{payload['appointment_id']} has been cancelled."
        for uid in (payload["patient_id"], payload["doctor_id"]):
            NotificationService._notify(
                uid, "appointment_cancelled", message, subject="Appointment Cancelled"
            )

    @staticmethod
    def follow_up_scheduled(payload):
        NotificationService._notify(
            payload["patient_id"],
            "follow_up_scheduled",
            f"Doctor scheduled follow-up #{payload['follow_up_id']}.",
            subject="Follow-up Scheduled",
        )

    @staticmethod
    def follow_up_reported(payload):
        NotificationService._notify(
            payload["doctor_id"],
            "follow_up_reported",
            f"Patient submitted report for follow-up #{payload['follow_up_id']}.",
            subject="Follow-up Report Submitted",
        )

    @staticmethod
    def follow_up_reviewed(payload):
        NotificationService._notify(
            payload["patient_id"],
            "follow_up_reviewed",
            f"Doctor reviewed follow-up #{payload['follow_up_id']}.",
            subject="Follow-up Reviewed",
        )

    @staticmethod
    def appointment_rescheduled(payload):
        message = (
            f"Appointment #{payload['appointment_id']} was moved to "
            f"{payload['new_start']:%Y-%m-%d %H:%M}."
        )
        for uid in (payload["patient_id"], payload["doctor_id"]):
            NotificationService._notify(
                uid,
                "appointment_rescheduled",
                message,
                subject="Appointment Rescheduled",
            )

    @staticmethod
    def consultation_requested(payload):
        receptionists = db.query(
            "SELECT user_id FROM users WHERE role = 'receptionist' AND is_active = 1"
        )
        message = (
            f"Online consultation requested for appointment #{payload['appointment_id']}."
        )
        for row in receptionists:
            NotificationService._notify(
                row.user_id,
                "consultation_requested",
                message,
                subject="Online Consultation Request",
            )

    @staticmethod
    def meeting_link_set(payload):
        message = (
            f"Meeting link for appointment #{payload['appointment_id']}: "
            f"{payload['meeting_link']}"
        )
        for uid in (payload["patient_id"], payload["doctor_id"]):
            NotificationService._notify(
                uid, "meeting_link_set", message, subject="Online Consultation Link"
            )

    @staticmethod
    def prescription_issued(payload):
        NotificationService._notify(
            payload["patient_id"],
            "prescription_issued",
            (
                f"Prescription #{payload['prescription_id']} was issued "
                f"for appointment #{payload['appointment_id']}."
            ),
            subject="New Prescription Issued",
        )

    @staticmethod
    def send_upcoming_appointment_reminders(hours_ahead=24, now=None):
        """FR-20: send reminders for scheduled appointments starting within `hours_ahead` hours."""
        now = now or datetime.now()
        window_end = now + timedelta(hours=hours_ahead)
        conn = db.get_connection()
        sent_items = []

        try:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT a.appointment_id, a.patient_id, a.type,
                       s.start_time, du.full_name AS doctor_name
                FROM appointments a WITH (UPDLOCK, READPAST, ROWLOCK)
                JOIN slots s ON s.slot_id = a.slot_id
                JOIN users du ON du.user_id = s.doctor_id
                WHERE a.status = 'Scheduled'
                  AND a.reminder_sent = 0
                  AND s.start_time > ?
                  AND s.start_time <= ?
                """,
                (now, window_end),
            )
            upcoming = cur.fetchall()

            for appointment_id, patient_id, appt_type, start_time, doctor_name in upcoming:
                message = (
                    f"Reminder: Appointment #{appointment_id} ({appt_type}) "
                    f"with Dr. {doctor_name} is on {start_time:%Y-%m-%d %H:%M}."
                )[:500]
                cur.execute(
                    "INSERT INTO notifications (user_id, type, message) VALUES (?, ?, ?)",
                    (patient_id, "appointment_reminder", message),
                )
                cur.execute(
                    "UPDATE appointments SET reminder_sent = 1 "
                    "WHERE appointment_id = ? AND reminder_sent = 0",
                    (appointment_id,),
                )
                if cur.rowcount == 1:
                    sent_items.append((patient_id, message))

            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

        for patient_id, message in sent_items:
            NotificationService._send_email_if_enabled(
                patient_id, "Upcoming Appointment Reminder", message
            )

        return len(sent_items)