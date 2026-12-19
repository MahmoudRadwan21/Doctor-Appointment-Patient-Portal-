from datetime import datetime, timedelta
import pyodbc
from models import db
from models.appointment_state import state_for
from models.errors import (
    AppointmentAccessError,
    InvalidStateError,
    SlotUnavailableError,
)
from models.events import EventPublisher
from models.slot import Slot


class Appointment:
    @staticmethod
    def book(patient_id, slot_id, appointment_type, reason=None, doctor_id=None):
        conn = db.get_connection()
        payload = None
        try:
            cur = conn.cursor()
            slot = Slot.lock_for_booking(cur, slot_id)
            if (
                slot is None
                or slot.status != "Available"
                or slot.start_time <= datetime.now()
                or (doctor_id is not None and int(slot.doctor_id) != int(doctor_id))
            ):
                raise SlotUnavailableError("Slot is no longer available")
            Slot.mark_booked(cur, slot_id)
            cur.execute(
                "INSERT INTO appointments (patient_id,slot_id,type,reason) OUTPUT INSERTED.appointment_id VALUES (?,?,?,?)",
                (patient_id, slot_id, appointment_type, reason),
            )
            aid = cur.fetchone()[0]
            conn.commit()
            payload = {
                "appointment_id": aid,
                "patient_id": patient_id,
                "doctor_id": slot.doctor_id,
                "start_time": slot.start_time,
                "type": appointment_type,
            }
        except pyodbc.IntegrityError as e:
            conn.rollback()
            if "one_scheduled_per_slot" in str(e):
                raise SlotUnavailableError("Slot is no longer available") from e
            raise
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

        EventPublisher.publish("appointment_booked", payload)
        return payload["appointment_id"]

    @staticmethod
    def list_for_patient(pid):
        return db.query(
            "SELECT a.appointment_id, a.status, a.type, a.reason, "
            "s.start_time, s.end_time, s.doctor_id, u.full_name AS doctor_name, "
            "cr.request_id, cr.status AS consultation_status, cr.meeting_link "
            "FROM appointments a "
            "JOIN slots s ON s.slot_id = a.slot_id "
            "JOIN doctors d ON d.user_id = s.doctor_id "
            "JOIN users u ON u.user_id = d.user_id "
            "LEFT JOIN consultation_requests cr ON cr.appointment_id = a.appointment_id "
            "WHERE a.patient_id = ? "
            "ORDER BY s.start_time DESC",
            (pid,),
        )

    @staticmethod
    def cancellation_details(aid):
        rows = db.query(
            "SELECT a.appointment_id,a.patient_id,a.slot_id,a.status,s.start_time,s.doctor_id FROM appointments a JOIN slots s ON s.slot_id=a.slot_id WHERE a.appointment_id=?",
            (aid,),
        )
        return rows[0] if rows else None

    @staticmethod
    def is_late_cancellation(aid, now=None):
        d = Appointment.cancellation_details(aid)
        if d is None:
            raise LookupError("Appointment not found")
        return d.start_time - (now or datetime.now()) < timedelta(hours=24)

    @staticmethod
    def cancel(aid, user_id, actor_role="patient", confirmed=False, now=None):
        if actor_role not in ("patient", "receptionist"):
            raise AppointmentAccessError()
        conn = db.get_connection()
        payload = None
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT a.patient_id,a.slot_id,a.status,s.doctor_id,s.start_time FROM appointments a WITH (UPDLOCK,ROWLOCK) JOIN slots s WITH (UPDLOCK,ROWLOCK) ON s.slot_id=a.slot_id WHERE a.appointment_id=?",
                (aid,),
            )
            row = cur.fetchone()
            if row is None:
                raise LookupError("Appointment not found")
            patient, slot, status, doctor, start = row
            if actor_role == "patient" and int(patient) != int(user_id):
                raise AppointmentAccessError()
            state_for(status).cancel()
            if start <= (now or datetime.now()):
                raise InvalidStateError("Past appointments cannot be cancelled.")
            if start - (now or datetime.now()) < timedelta(hours=24) and not confirmed:
                raise ValueError("Late cancellation requires confirmation")
            cur.execute(
                "UPDATE appointments SET status='Cancelled' WHERE appointment_id=? AND status='Scheduled'",
                (aid,),
            )
            if cur.rowcount != 1:
                raise InvalidStateError("Appointment is no longer scheduled")
            if not Slot.release_booked(cur, slot):
                raise InvalidStateError("Booked slot could not be released")
            conn.commit()
            payload = {
                "appointment_id": aid,
                "patient_id": patient,
                "doctor_id": doctor,
                "actor_id": user_id,
                "actor_role": actor_role,
            }
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        EventPublisher.publish("appointment_cancelled", payload)
        return payload

    @staticmethod
    def list_for_doctor(doctor_id):
        return db.query(
            """
            SELECT
                a.appointment_id,
                a.patient_id,
                a.status,
                a.type,
                a.reason,
                s.start_time,
                s.end_time,
                u.full_name AS patient_name,
                cr.status AS consultation_status,
                cr.meeting_link
            FROM appointments a
            JOIN slots s ON s.slot_id = a.slot_id
            JOIN patients p ON p.user_id = a.patient_id
            JOIN users u ON u.user_id = p.user_id
            LEFT JOIN consultation_requests cr ON cr.appointment_id = a.appointment_id
            WHERE s.doctor_id = ?
            ORDER BY s.start_time DESC
            """,
            (doctor_id,),
        )


    @staticmethod
    def update_status(aid, doctor_id, new_status, now=None):
        if new_status not in ("Completed", "No-Show"):
            raise ValueError("Invalid appointment status.")

        conn = db.get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT a.status, s.doctor_id, s.end_time
                FROM appointments a WITH (UPDLOCK, ROWLOCK)
                JOIN slots s ON s.slot_id = a.slot_id
                WHERE a.appointment_id = ?
                """,
                (aid,),
            )
            row = cur.fetchone()

            if row is None:
                raise LookupError("Appointment not found.")

            status, owner_id, end_time = row

            if int(owner_id) != int(doctor_id):
                raise AppointmentAccessError()

            current_state = state_for(status)

            if new_status == "Completed":
                next_state = current_state.complete()
            else:
                next_state = current_state.no_show()

            if end_time > (now or datetime.now()):
                raise InvalidStateError(
                    "Appointment cannot be completed before its end time."
                )

            cur.execute(
                """
                UPDATE appointments
                SET status = ?
                WHERE appointment_id = ? AND status = ?
                """,
                (next_state.status, aid, status),
            )

            if cur.rowcount != 1:
                raise InvalidStateError("Appointment status could not be updated.")

            conn.commit()
            return True

        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def list_all(status=None, doctor_id=None, day=None):
        """FR-12: every appointment, optionally filtered, for the receptionist."""
        sql = (
            "SELECT a.appointment_id, a.status, a.type, a.reason, "
            "s.start_time, s.end_time, s.doctor_id, du.full_name AS doctor_name, "
            "a.patient_id, pu.full_name AS patient_name, "
            "(SELECT COUNT(*) FROM appointments ns "
            " WHERE ns.patient_id = a.patient_id AND ns.status = 'No-Show') AS no_show_count "
            "FROM appointments a "
            "JOIN slots s ON s.slot_id = a.slot_id "
            "JOIN users du ON du.user_id = s.doctor_id "
            "JOIN users pu ON pu.user_id = a.patient_id "
            "WHERE 1 = 1"
        )
        params = []
        if status:
            sql += " AND a.status = ?"
            params.append(status)
        if doctor_id:
            sql += " AND s.doctor_id = ?"
            params.append(doctor_id)
        if day:
            sql += " AND CAST(s.start_time AS DATE) = ?"
            params.append(day)
        sql += " ORDER BY s.start_time DESC"
        return db.query(sql, tuple(params))

    @staticmethod
    def reschedule(aid, new_slot_id, actor_id, now=None):
        """FR-12: move a scheduled appointment to a free slot of the same doctor."""
        now = now or datetime.now()
        conn = db.get_connection()
        payload = None
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT a.patient_id, a.slot_id, a.status, s.doctor_id, s.start_time "
                "FROM appointments a WITH (UPDLOCK, ROWLOCK) "
                "JOIN slots s ON s.slot_id = a.slot_id "
                "WHERE a.appointment_id = ?",
                (aid,),
            )
            row = cur.fetchone()
            if row is None:
                raise LookupError("Appointment not found")
            patient, old_slot, status, doctor, old_start = row
            if status != "Scheduled":
                raise InvalidStateError("Only scheduled appointments can be rescheduled.")
            if old_start <= now:
                raise InvalidStateError("Past appointments cannot be rescheduled.")
            if int(new_slot_id) == int(old_slot):
                raise SlotUnavailableError("Choose a different slot")

            new = Slot.lock_for_booking(cur, new_slot_id)
            if (
                new is None
                or new.status != "Available"
                or new.start_time <= now
                or int(new.doctor_id) != int(doctor)
            ):
                raise SlotUnavailableError("Slot is no longer available")

            cur.execute(
                "UPDATE appointments SET slot_id = ? "
                "WHERE appointment_id = ? AND status = 'Scheduled'",
                (new_slot_id, aid),
            )
            if cur.rowcount != 1:
                raise InvalidStateError("Appointment is no longer scheduled")
            Slot.mark_booked(cur, new_slot_id)
            if not Slot.release_booked(cur, old_slot):
                raise InvalidStateError("Booked slot could not be released")
            conn.commit()
            payload = {
                "appointment_id": aid,
                "patient_id": patient,
                "doctor_id": doctor,
                "actor_id": actor_id,
                "old_start": old_start,
                "new_start": new.start_time,
            }
        except pyodbc.IntegrityError as e:
            conn.rollback()
            raise SlotUnavailableError("Slot is no longer available") from e
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        EventPublisher.publish("appointment_rescheduled", payload)
        return payload