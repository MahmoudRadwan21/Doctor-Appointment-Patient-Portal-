from models import db


class ActivityLogger:
    @staticmethod
    def log(user_id, action, details=None):
        if details is not None:
            details = details[:500]
        db.execute(
            "INSERT INTO activity_logs (user_id, action, details) VALUES (?, ?, ?)",
            (user_id, action, details),
        )