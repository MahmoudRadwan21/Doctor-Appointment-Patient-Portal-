from models import db


class Notification:
    @staticmethod
    def create(user_id, notif_type, message):
        notif_type = (notif_type or "").strip()[:30]
        message = (message or "").strip()[:500]
        if not notif_type or not message:
            raise ValueError("Notification type and message are required.")

        conn = db.get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO notifications (user_id, type, message) "
                "OUTPUT INSERTED.notification_id VALUES (?, ?, ?)",
                (user_id, notif_type, message),
            )
            notification_id = cur.fetchone()[0]
            conn.commit()
            return notification_id
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def list_for_user(user_id, unread_only=False):
        sql = (
            "SELECT TOP 100 notification_id, user_id, type, message, is_read, created_at "
            "FROM notifications WHERE user_id = ?"
        )
        if unread_only:
            sql += " AND is_read = 0"
        sql += " ORDER BY created_at DESC, notification_id DESC"
        return db.query(sql, (user_id,))

    @staticmethod
    def count_unread(user_id):
        rows = db.query(
            "SELECT COUNT(*) AS unread_count FROM notifications "
            "WHERE user_id = ? AND is_read = 0",
            (user_id,),
        )
        if not rows:
            return 0
        count = getattr(rows[0], "unread_count", None)
        return int(count) if isinstance(count, int) else 0

    @staticmethod
    def mark_read(notification_id, user_id):
        conn = db.get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT user_id, is_read FROM notifications WITH (UPDLOCK, ROWLOCK) "
                "WHERE notification_id = ?",
                (notification_id,),
            )
            row = cur.fetchone()
            if row is None:
                raise LookupError("Notification not found.")

            owner_id, is_read = row
            if int(owner_id) != int(user_id):
                raise PermissionError("You cannot modify this notification.")

            if not is_read:
                cur.execute(
                    "UPDATE notifications SET is_read = 1 WHERE notification_id = ?",
                    (notification_id,),
                )
            conn.commit()
            return True
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def mark_all_read(user_id):
        conn = db.get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "UPDATE notifications SET is_read = 1 "
                "WHERE user_id = ? AND is_read = 0",
                (user_id,),
            )
            updated = cur.rowcount
            conn.commit()
            return updated
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()