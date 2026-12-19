import secrets

from werkzeug.security import generate_password_hash

from models import db

STATUSES = ("Scheduled", "Completed", "Cancelled", "No-Show")


class StaffError(Exception):
    pass


class Admin:
    STAFF_ROLES = ("doctor", "receptionist")

    @staticmethod
    def create_staff(full_name, email, role, specialty_id=None, bio=None, temp_password=None):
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
                "INSERT INTO users (full_name, email, password_hash, role, must_change_password) "
                "OUTPUT INSERTED.user_id VALUES (?, ?, ?, ?, 1)",
                (full_name, email, pw_hash, role),
            )
            user_id = cur.fetchone()[0]
            if role == "doctor":
                cur.execute(
                    "INSERT INTO doctors (user_id, specialty_id, bio) VALUES (?, ?, ?)",
                    (user_id, specialty_id, bio),
                )
            conn.commit()
            return user_id, temp_password
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def appointment_stats():
        counts = {status: 0 for status in STATUSES}
        for row in db.query("SELECT status, COUNT(*) AS total FROM appointments GROUP BY status"):
            counts[row.status] = row.total
        return counts

    @staticmethod
    def user_counts():
        return db.query("SELECT role, COUNT(*) AS total FROM users GROUP BY role ORDER BY role")

    @staticmethod
    def activity_logs(start=None, end=None, limit=100):
        sql = (
            "SELECT TOP (?) l.log_id, l.created_at, l.action, l.details, u.full_name "
            "FROM activity_logs l LEFT JOIN users u ON u.user_id = l.user_id WHERE 1 = 1"
        )
        params = [int(limit)]
        if start:
            sql += " AND CAST(l.created_at AS DATE) >= ?"
            params.append(start)
        if end:
            sql += " AND CAST(l.created_at AS DATE) <= ?"
            params.append(end)
        sql += " ORDER BY l.created_at DESC, l.log_id DESC"
        return db.query(sql, tuple(params))

    @staticmethod
    def locked_users():
        return db.query(
            "SELECT user_id, full_name, email, role, failed_attempts, locked_until "
            "FROM users WHERE locked_until IS NOT NULL AND locked_until > SYSDATETIME() "
            "ORDER BY locked_until DESC"
        )

    @staticmethod
    def unlock_user(user_id):
        db.execute(
            "UPDATE users SET failed_attempts = 0, locked_until = NULL WHERE user_id = ?",
            (user_id,),
        )
