import re

from models import db

_PHONE_RE = re.compile(r"^[+\d\s\-()]{7,20}$")


class PatientProfileError(Exception):
    pass


class Patient:
    @staticmethod
    def search(text):
        """FR-12: find active patients by name, email or phone."""
        like = "%" + text.strip() + "%"
        return db.query(
            "SELECT TOP 20 u.user_id, u.full_name, u.email, p.phone, "
            "(SELECT COUNT(*) FROM appointments a "
            " WHERE a.patient_id = u.user_id AND a.status = 'No-Show') AS no_show_count "
            "FROM users u JOIN patients p ON p.user_id = u.user_id "
            "WHERE u.is_active = 1 "
            "AND (u.full_name LIKE ? OR u.email LIKE ? OR p.phone LIKE ?) "
            "ORDER BY u.full_name",
            (like, like, like),
        )

    @staticmethod
    def find_by_id(user_id):
        rows = db.query(
            "SELECT u.user_id, u.full_name, u.email, p.phone, "
            "(SELECT COUNT(*) FROM appointments a "
            " WHERE a.patient_id = u.user_id AND a.status = 'No-Show') AS no_show_count "
            "FROM users u JOIN patients p ON p.user_id = u.user_id "
            "WHERE u.user_id = ? AND u.is_active = 1",
            (user_id,),
        )
        return rows[0] if rows else None

    @staticmethod
    def validate_profile(full_name, phone):
        """FR-23: validate patient full name and optional phone number."""
        cleaned_name = (full_name or "").strip()
        if len(cleaned_name) < 2 or len(cleaned_name) > 100:
            raise PatientProfileError("err_profile_name")

        cleaned_phone = (phone or "").strip()
        if cleaned_phone:
            digit_count = sum(ch.isdigit() for ch in cleaned_phone)
            if not _PHONE_RE.match(cleaned_phone) or digit_count < 7:
                raise PatientProfileError("err_profile_phone")
            return cleaned_name, cleaned_phone
        return cleaned_name, None

    @staticmethod
    def update_profile(user_id, full_name, phone):
        """FR-23: update an active patient's full name and phone in one transaction."""
        cleaned_name, cleaned_phone = Patient.validate_profile(full_name, phone)
        conn = db.get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "UPDATE users SET full_name = ? WHERE user_id = ? AND is_active = 1",
                (cleaned_name, int(user_id)),
            )
            if cur.rowcount == 0:
                conn.rollback()
                raise LookupError("Patient not found.")
            cur.execute(
                "UPDATE patients SET phone = ? WHERE user_id = ?",
                (cleaned_phone, int(user_id)),
            )
            if cur.rowcount == 0:
                conn.rollback()
                raise LookupError("Patient profile row not found.")
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return Patient.find_by_id(user_id)
