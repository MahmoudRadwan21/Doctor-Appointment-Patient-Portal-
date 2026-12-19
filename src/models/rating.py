import pyodbc

from models import db
from models.errors import AppointmentAccessError


class RatingError(Exception):
    pass


class Rating:
    @staticmethod
    def appointment_for_patient(appointment_id, patient_id):
        rows = db.query(
            "SELECT appointment_id, patient_id, status FROM appointments WHERE appointment_id = ?",
            (appointment_id,),
        )
        if not rows:
            raise LookupError("Appointment not found")
        if int(rows[0].patient_id) != int(patient_id):
            raise AppointmentAccessError()
        return rows[0]

    @staticmethod
    def submit(appointment_id, patient_id, score, comment=None):
        try:
            score = int(score)
        except (TypeError, ValueError):
            raise RatingError("rating_invalid_score")
        if score < 1 or score > 5:
            raise RatingError("rating_invalid_score")
        comment = (comment or "").strip()
        if len(comment) > 1000:
            raise RatingError("rating_comment_long")
        appointment = Rating.appointment_for_patient(appointment_id, patient_id)
        if appointment.status != "Completed":
            raise RatingError("rating_not_completed")
        if db.query("SELECT 1 AS ok FROM ratings WHERE appointment_id = ?", (appointment_id,)):
            raise RatingError("rating_exists")
        try:
            db.execute(
                "INSERT INTO ratings (appointment_id, score, comment) VALUES (?, ?, ?)",
                (appointment_id, score, comment or None),
            )
        except pyodbc.IntegrityError as exc:
            raise RatingError("rating_exists") from exc

    @staticmethod
    def list_for_patient(patient_id):
        return db.query(
            "SELECT a.appointment_id, s.start_time, u.full_name AS doctor_name, r.score, r.comment "
            "FROM appointments a "
            "JOIN slots s ON s.slot_id = a.slot_id "
            "JOIN users u ON u.user_id = s.doctor_id "
            "LEFT JOIN ratings r ON r.appointment_id = a.appointment_id "
            "WHERE a.patient_id = ? AND a.status = 'Completed' "
            "ORDER BY s.start_time DESC",
            (patient_id,),
        )
