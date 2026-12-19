import pyodbc

from models import db
from models.errors import AppointmentAccessError, ConsultationError
from models.events import EventPublisher


class ConsultationRequest:
    @staticmethod
    def create(appointment_id, patient_id):
        """FR-15: patient requests an online consultation for an Online Scheduled appointment."""
        conn = db.get_connection()
        payload = None
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT a.patient_id, a.type, a.status, s.doctor_id, s.start_time "
                "FROM appointments a WITH (UPDLOCK, ROWLOCK) "
                "JOIN slots s ON s.slot_id = a.slot_id "
                "WHERE a.appointment_id = ?",
                (appointment_id,),
            )
            row = cur.fetchone()
            if row is None:
                raise LookupError("Appointment not found.")

            owner_id, appt_type, status, doctor_id, start_time = row
            if int(owner_id) != int(patient_id):
                raise AppointmentAccessError()
            if appt_type != "Online":
                raise ConsultationError("Only online appointments support consultation requests.")
            if status != "Scheduled":
                raise ConsultationError("Only scheduled appointments can request a consultation.")

            cur.execute(
                "SELECT 1 FROM consultation_requests WHERE appointment_id = ?",
                (appointment_id,),
            )
            if cur.fetchone() is not None:
                raise ConsultationError("A consultation request already exists for this appointment.")

            cur.execute(
                "INSERT INTO consultation_requests (appointment_id, status) "
                "OUTPUT INSERTED.request_id VALUES (?, 'Pending')",
                (appointment_id,),
            )
            request_id = cur.fetchone()[0]
            conn.commit()
            payload = {
                "request_id": request_id,
                "appointment_id": appointment_id,
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "start_time": start_time,
            }
        except pyodbc.IntegrityError as exc:
            conn.rollback()
            raise ConsultationError("A consultation request already exists for this appointment.") from exc
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

        EventPublisher.publish("consultation_requested", payload)
        return payload["request_id"]

    @staticmethod
    def find_pending():
        """FR-15: list all pending consultation requests for the receptionist."""
        return db.query(
            "SELECT cr.request_id, cr.appointment_id, cr.status, cr.meeting_link, cr.created_at, "
            "a.patient_id, pu.full_name AS patient_name, "
            "s.doctor_id, du.full_name AS doctor_name, "
            "s.start_time, s.end_time "
            "FROM consultation_requests cr "
            "JOIN appointments a ON a.appointment_id = cr.appointment_id "
            "JOIN slots s ON s.slot_id = a.slot_id "
            "JOIN users pu ON pu.user_id = a.patient_id "
            "JOIN users du ON du.user_id = s.doctor_id "
            "WHERE cr.status = 'Pending' AND a.status = 'Scheduled' "
            "AND s.start_time > SYSDATETIME() "
            "ORDER BY s.start_time ASC"
        )

    @staticmethod
    def find_sent():
        """FR-15: list recently completed requests with generated meeting links."""
        return db.query(
            "SELECT TOP 30 cr.request_id, cr.appointment_id, cr.status, cr.meeting_link, cr.created_at, "
            "a.patient_id, pu.full_name AS patient_name, "
            "s.doctor_id, du.full_name AS doctor_name, "
            "s.start_time, s.end_time "
            "FROM consultation_requests cr "
            "JOIN appointments a ON a.appointment_id = cr.appointment_id "
            "JOIN slots s ON s.slot_id = a.slot_id "
            "JOIN users pu ON pu.user_id = a.patient_id "
            "JOIN users du ON du.user_id = s.doctor_id "
            "WHERE cr.status = 'Link Sent' AND a.status = 'Scheduled' "
            "ORDER BY cr.created_at DESC"
        )

    @staticmethod
    def set_link(request_id, link, actor_id):
        """FR-15: receptionist attaches a Jitsi meeting link to a Pending request."""
        link = (link or "").strip()
        if not link or len(link) > 500 or not link.startswith("https://"):
            raise ConsultationError("Invalid meeting link.")

        conn = db.get_connection()
        payload = None
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT cr.status, cr.appointment_id, a.patient_id, s.doctor_id, s.start_time, a.status "
                "FROM consultation_requests cr WITH (UPDLOCK, ROWLOCK) "
                "JOIN appointments a ON a.appointment_id = cr.appointment_id "
                "JOIN slots s ON s.slot_id = a.slot_id "
                "WHERE cr.request_id = ?",
                (request_id,),
            )
            row = cur.fetchone()
            if row is None:
                raise ConsultationError("Consultation request not found.")

            status, appointment_id, patient_id, doctor_id, start_time, appt_status = row
            if appt_status != "Scheduled":
                raise ConsultationError("The appointment is no longer scheduled.")
            if status != "Pending":
                raise ConsultationError("Meeting link has already been set for this request.")

            cur.execute(
                "UPDATE consultation_requests "
                "SET status = 'Link Sent', meeting_link = ? "
                "WHERE request_id = ? AND status = 'Pending'",
                (link, request_id),
            )
            if cur.rowcount != 1:
                raise ConsultationError("Consultation request is no longer pending.")

            conn.commit()
            payload = {
                "request_id": request_id,
                "appointment_id": appointment_id,
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "actor_id": actor_id,
                "meeting_link": link,
                "start_time": start_time,
            }
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

        EventPublisher.publish("meeting_link_set", payload)
        return payload