import secrets
from werkzeug.security import generate_password_hash
from models import db


class StaffError(Exception):
    pass


class Admin:
    STAFF_ROLES = ("doctor", "receptionist")

    @staticmethod
    def create_staff(full_name, email, role, specialty_id=None, bio=None, temp_password=None):
        """FR-2: create a doctor/receptionist account in ONE transaction.
        Returns (user_id, temp_password). must_change_password = 1."""
        full_name = (full_name or "").strip()
        email = (email or "").strip().lower()
        if not full_name or "@" not in email:
            raise StaffError("Name and a valid email are required.")
        if role not in Admin.STAFF_ROLES:
            raise StaffError("Invalid role.")
        if role == "doctor" and not specialty_id:
            raise StaffError("A doctor needs a specialty.")
        if db.query("SELECT 1 AS ok FROM users WHERE email = ?", (email,)):
            raise StaffError("This email is already registered.")

        temp_password = temp_password or secrets.token_urlsafe(8)
        pw_hash = generate_password_hash(temp_password)

        conn = db.get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """INSERT INTO users (full_name, email, password_hash, role, must_change_password)
                   OUTPUT INSERTED.user_id VALUES (?, ?, ?, ?, 1)""",
                (full_name, email, pw_hash, role))
            user_id = cur.fetchone()[0]
            if role == "doctor":
                cur.execute(
                    "INSERT INTO doctors (user_id, specialty_id, bio) VALUES (?, ?, ?)",
                    (user_id, specialty_id, bio))
            conn.commit()
            return user_id, temp_password
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
