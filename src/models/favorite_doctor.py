import pyodbc

from models import db


class FavoriteDoctorError(Exception):
    pass


class FavoriteDoctor:
    @staticmethod
    def _ensure_doctor_exists(doctor_id):
        try:
            doctor_id = int(doctor_id)
        except (TypeError, ValueError):
            raise FavoriteDoctorError("Invalid doctor ID.")
        rows = db.query(
            "SELECT doctor_id FROM doctors WHERE doctor_id = ?",
            (doctor_id,),
        )
        if not rows:
            raise LookupError("Doctor not found.")
        return doctor_id

    @staticmethod
    def add_favorite(patient_id, doctor_id):
        doctor_id = FavoriteDoctor._ensure_doctor_exists(doctor_id)
        existing = db.query(
            "SELECT 1 AS ok FROM favorite_doctors WHERE patient_id = ? AND doctor_id = ?",
            (patient_id, doctor_id),
        )
        if existing:
            return False  # already saved; idempotent (no duplicate)
        try:
            db.execute(
                "INSERT INTO favorite_doctors (patient_id, doctor_id) VALUES (?, ?)",
                (patient_id, doctor_id),
            )
        except pyodbc.IntegrityError:
            return False
        return True

    @staticmethod
    def remove_favorite(patient_id, doctor_id):
        try:
            doctor_id = int(doctor_id)
        except (TypeError, ValueError):
            raise FavoriteDoctorError("Invalid doctor ID.")
        db.execute(
            "DELETE FROM favorite_doctors WHERE patient_id = ? AND doctor_id = ?",
            (patient_id, doctor_id),
        )

    @staticmethod
    def is_favorite(patient_id, doctor_id):
        rows = db.query(
            "SELECT 1 AS ok FROM favorite_doctors WHERE patient_id = ? AND doctor_id = ?",
            (patient_id, doctor_id),
        )
        return bool(rows)

    @staticmethod
    def list_favorites(patient_id):
        return db.query(
            "SELECT f.doctor_id, f.created_at, u.full_name AS doctor_name, "
            "s.name AS specialty_name "
            "FROM favorite_doctors f "
            "JOIN doctors d ON d.doctor_id = f.doctor_id "
            "JOIN users u ON u.user_id = d.doctor_id "
            "LEFT JOIN specialties s ON s.specialty_id = d.specialty_id "
            "WHERE f.patient_id = ? "
            "ORDER BY f.created_at DESC",
            (patient_id,),
        )