
from datetime import date, datetime

from models import db
from models.events import EventPublisher


class FollowUp:
    @staticmethod
    def schedule(appointment_id, doctor_id, due_date, instructions):
        if isinstance(due_date, str):
            due_date = date.fromisoformat(due_date)

        if due_date < date.today():
            raise ValueError("Follow-up date cannot be in the past.")

        instructions = (instructions or "").strip()
        if not instructions or len(instructions) > 1000:
            raise ValueError("Instructions must be between 1 and 1000 characters.")

        conn = db.get_connection()
        payload = None

        try:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT a.patient_id, a.status, s.doctor_id
                FROM appointments a WITH (UPDLOCK, ROWLOCK)
                JOIN slots s ON s.slot_id = a.slot_id
                WHERE a.appointment_id = ?
                """,
                (appointment_id,),
            )
            row = cur.fetchone()

            if row is None:
                raise LookupError("Appointment not found.")

            patient_id, status, owner_id = row

            if int(owner_id) != int(doctor_id):
                raise PermissionError("You cannot access this appointment.")

            if status != "Completed":
                raise ValueError("Follow-up requires a completed appointment.")

            cur.execute(
                "SELECT 1 FROM follow_ups WHERE appointment_id = ?",
                (appointment_id,),
            )
            if cur.fetchone():
                raise ValueError("A follow-up already exists for this appointment.")

            cur.execute(
                """
                INSERT INTO follow_ups
                    (appointment_id, due_date, instructions)
                OUTPUT INSERTED.follow_up_id
                VALUES (?, ?, ?)
                """,
                (appointment_id, due_date, instructions),
            )
            follow_up_id = cur.fetchone()[0]
            conn.commit()

            payload = {
                "follow_up_id": follow_up_id,
                "appointment_id": appointment_id,
                "patient_id": patient_id,
                "doctor_id": doctor_id,
            }

        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

        EventPublisher.publish("follow_up_scheduled", payload)
        return follow_up_id

    @staticmethod
    def submit_report(follow_up_id, patient_id, symptoms):
        symptoms = (symptoms or "").strip()
        if not symptoms or len(symptoms) > 2000:
            raise ValueError("Report must be between 1 and 2000 characters.")

        conn = db.get_connection()
        payload = None

        try:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT f.status, a.patient_id, s.doctor_id
                FROM follow_ups f WITH (UPDLOCK, ROWLOCK)
                JOIN appointments a ON a.appointment_id = f.appointment_id
                JOIN slots s ON s.slot_id = a.slot_id
                WHERE f.follow_up_id = ?
                """,
                (follow_up_id,),
            )
            row = cur.fetchone()

            if row is None:
                raise LookupError("Follow-up not found.")

            status, owner_id, doctor_id = row

            if int(owner_id) != int(patient_id):
                raise PermissionError("You cannot access this follow-up.")

            if status != "Pending":
                raise ValueError("This follow-up is no longer pending.")

            cur.execute(
                """
                INSERT INTO follow_up_reports (follow_up_id, symptoms)
                VALUES (?, ?)
                """,
                (follow_up_id, symptoms),
            )

            cur.execute(
                """
                UPDATE follow_ups
                SET status = 'Reported'
                WHERE follow_up_id = ? AND status = 'Pending'
                """,
                (follow_up_id,),
            )

            if cur.rowcount != 1:
                raise ValueError("Follow-up status changed. Please try again.")

            conn.commit()

            payload = {
                "follow_up_id": follow_up_id,
                "patient_id": patient_id,
                "doctor_id": doctor_id,
            }

        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

        EventPublisher.publish("follow_up_reported", payload)
        return True

    @staticmethod
    def respond(follow_up_id, doctor_id, response):
        response = (response or "").strip()
        if not response or len(response) > 2000:
            raise ValueError("Response must be between 1 and 2000 characters.")

        conn = db.get_connection()
        payload = None

        try:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT f.status, a.patient_id, s.doctor_id
                FROM follow_ups f WITH (UPDLOCK, ROWLOCK)
                JOIN appointments a ON a.appointment_id = f.appointment_id
                JOIN slots s ON s.slot_id = a.slot_id
                WHERE f.follow_up_id = ?
                """,
                (follow_up_id,),
            )
            row = cur.fetchone()

            if row is None:
                raise LookupError("Follow-up not found.")

            status, patient_id, owner_id = row

            if int(owner_id) != int(doctor_id):
                raise PermissionError("You cannot access this follow-up.")

            if status != "Reported":
                raise ValueError("Only reported follow-ups can be reviewed.")

            cur.execute(
                """
                UPDATE follow_up_reports
                SET doctor_response = ?, reviewed_at = SYSDATETIME()
                WHERE follow_up_id = ?
                """,
                (response, follow_up_id),
            )

            if cur.rowcount != 1:
                raise ValueError("Follow-up report not found.")

            cur.execute(
                """
                UPDATE follow_ups
                SET status = 'Reviewed'
                WHERE follow_up_id = ? AND status = 'Reported'
                """,
                (follow_up_id,),
            )

            if cur.rowcount != 1:
                raise ValueError("Follow-up status changed. Please try again.")

            conn.commit()

            payload = {
                "follow_up_id": follow_up_id,
                "patient_id": patient_id,
                "doctor_id": doctor_id,
            }

        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

        EventPublisher.publish("follow_up_reviewed", payload)
        return True
    @staticmethod
    def list_for_patient(patient_id):
        return db.query(
            """
            SELECT f.follow_up_id, f.due_date, f.instructions, f.status,
                   a.appointment_id, u.full_name AS doctor_name,
                   r.symptoms, r.doctor_response, r.submitted_at, r.reviewed_at
            FROM follow_ups f
            JOIN appointments a ON a.appointment_id = f.appointment_id
            JOIN slots s ON s.slot_id = a.slot_id
            JOIN users u ON u.user_id = s.doctor_id
            LEFT JOIN follow_up_reports r ON r.follow_up_id = f.follow_up_id
            WHERE a.patient_id = ?
            ORDER BY f.due_date DESC
            """,
            (patient_id,),
        )

    @staticmethod
    def list_for_doctor(doctor_id):
        return db.query(
            """
            SELECT f.follow_up_id, f.due_date, f.instructions, f.status,
                   a.appointment_id, a.patient_id,
                   u.full_name AS patient_name,
                   r.symptoms, r.submitted_at, r.doctor_response, r.reviewed_at
            FROM follow_ups f
            JOIN appointments a ON a.appointment_id = f.appointment_id
            JOIN slots s ON s.slot_id = a.slot_id
            JOIN users u ON u.user_id = a.patient_id
            LEFT JOIN follow_up_reports r ON r.follow_up_id = f.follow_up_id
            WHERE s.doctor_id = ?
            ORDER BY f.due_date DESC
            """,
            (doctor_id,),
        )

    @staticmethod
    def send_due_reminders():
        conn = db.get_connection()
        sent_count = 0

        try:
            cur = conn.cursor()

            cur.execute(
                """
                SELECT f.follow_up_id, a.patient_id
                FROM follow_ups f WITH (UPDLOCK, READPAST, ROWLOCK)
                JOIN appointments a
                    ON a.appointment_id = f.appointment_id
                WHERE f.status = 'Pending'
                  AND f.due_date <= CAST(GETDATE() AS DATE)
                  AND f.reminder_sent = 0
                """
            )

            due_follow_ups = cur.fetchall()

            for follow_up_id, patient_id in due_follow_ups:
                cur.execute(
                    """
                    INSERT INTO notifications (user_id, type, message)
                    VALUES (?, ?, ?)
                    """,
                    (
                        patient_id,
                        "follow_up_due",
                        f"Your follow-up #{follow_up_id} is due. Please submit your progress report.",
                    ),
                )

                cur.execute(
                    """
                    UPDATE follow_ups
                    SET reminder_sent = 1
                    WHERE follow_up_id = ?
                      AND reminder_sent = 0
                    """,
                    (follow_up_id,),
                )

                if cur.rowcount == 1:
                    sent_count += 1

            conn.commit()
            return sent_count

        except Exception:
            conn.rollback()
            raise

        finally:
            conn.close()
