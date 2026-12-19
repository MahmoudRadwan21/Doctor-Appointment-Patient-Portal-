from models import db


class Patient:
    @staticmethod
    def search(text):
        """FR-12: find active patients by name, email or phone."""
        like = "%" + text.strip() + "%"
        return db.query(
            "SELECT TOP 20 u.user_id, u.full_name, u.email, p.phone "
            "FROM users u JOIN patients p ON p.user_id = u.user_id "
            "WHERE u.is_active = 1 "
            "AND (u.full_name LIKE ? OR u.email LIKE ? OR p.phone LIKE ?) "
            "ORDER BY u.full_name",
            (like, like, like),
        )

    @staticmethod
    def find_by_id(user_id):
        rows = db.query(
            "SELECT u.user_id, u.full_name, u.email "
            "FROM users u JOIN patients p ON p.user_id = u.user_id "
            "WHERE u.user_id = ? AND u.is_active = 1",
            (user_id,),
        )
        return rows[0] if rows else None