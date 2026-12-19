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
    def activity_logs(start=None, end=None, limit=100, action=None, user_query=None):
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
        if action and action.strip():
            sql += " AND l.action = ?"
            params.append(action.strip())
        if user_query and user_query.strip():
            like = "%" + user_query.strip() + "%"
            sql += " AND (u.full_name LIKE ? OR u.email LIKE ?)"
            params.extend([like, like])
        sql += " ORDER BY l.created_at DESC, l.log_id DESC"
        return db.query(sql, tuple(params))

    @staticmethod
    def activity_actions():
        """FR-22: distinct action names for the admin activity log filter."""
        rows = db.query("SELECT DISTINCT action FROM activity_logs ORDER BY action")
        return [row.action for row in rows]

    @staticmethod
    def list_users(role=None, query=None):
        """FR-21: list user accounts for admin status management."""
        sql = (
            "SELECT user_id, full_name, email, role, is_active, failed_attempts, locked_until "
            "FROM users WHERE 1 = 1"
        )
        params = []
        valid_roles = ("patient", "doctor", "receptionist", "admin")
        if role in valid_roles:
            sql += " AND role = ?"
            params.append(role)
        if query and query.strip():
            like = "%" + query.strip() + "%"
            sql += " AND (full_name LIKE ? OR email LIKE ?)"
            params.extend([like, like])
        sql += " ORDER BY role, full_name"
        return db.query(sql, tuple(params))

    @staticmethod
    def set_user_active(user_id, is_active, actor_id):
        """FR-21: activate or deactivate a user account (prevents self-deactivation)."""
        target_active = bool(is_active)
        if int(user_id) == int(actor_id) and not target_active:
            raise StaffError("err_self_deactivate")

        conn = db.get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "UPDATE users SET is_active = ? WHERE user_id = ?",
                (1 if target_active else 0, int(user_id)),
            )
            if cur.rowcount == 0:
                conn.rollback()
                raise LookupError("User not found.")
            conn.commit()
            return True
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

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
