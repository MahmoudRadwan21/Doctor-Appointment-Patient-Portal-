import hashlib
import secrets
from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash

from models import db
from models.activity_logger import ActivityLogger
from models.errors import InvalidResetTokenError

DEFAULT_EXPIRY_MINUTES = 30


class PasswordResetToken:
    @staticmethod
    def hash_token(raw_token):
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    @staticmethod
    def generate(user_id, expiry_minutes=DEFAULT_EXPIRY_MINUTES):
        raw_token = secrets.token_urlsafe(32)
        token_hash = PasswordResetToken.hash_token(raw_token)
        expires_at = datetime.now() + timedelta(minutes=expiry_minutes)

        conn = db.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE password_reset_tokens SET used = 1 WHERE user_id = ? AND used = 0",
                (user_id,),
            )
            cursor.execute(
                "INSERT INTO password_reset_tokens (user_id, token_hash, expires_at, used) "
                "VALUES (?, ?, ?, 0)",
                (user_id, token_hash, expires_at),
            )
            conn.commit()
            return raw_token
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def validate(raw_token):
        if not raw_token:
            return None
        token_hash = PasswordResetToken.hash_token(raw_token)
        rows = db.query(
            "SELECT t.token_id, t.user_id, t.expires_at, t.used "
            "FROM password_reset_tokens t "
            "JOIN users u ON u.user_id = t.user_id "
            "WHERE t.token_hash = ? AND t.used = 0 AND t.expires_at > ? AND u.is_active = 1",
            (token_hash, datetime.now()),
        )
        return rows[0] if rows else None

    @staticmethod
    def mark_used(token_id):
        db.execute(
            "UPDATE password_reset_tokens SET used = 1 WHERE token_id = ?",
            (token_id,),
        )

    @staticmethod
    def consume_and_reset_password(raw_token, new_password):
        if not raw_token:
            raise InvalidResetTokenError()
        token_hash = PasswordResetToken.hash_token(raw_token)

        conn = db.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT t.token_id, t.user_id, t.expires_at, t.used, u.is_active "
                "FROM password_reset_tokens t WITH (UPDLOCK, HOLDLOCK) "
                "JOIN users u ON u.user_id = t.user_id "
                "WHERE t.token_hash = ?",
                (token_hash,),
            )
            row = cursor.fetchone()
            if (
                row is None
                or row.used
                or row.expires_at <= datetime.now()
                or not row.is_active
            ):
                conn.rollback()
                raise InvalidResetTokenError()

            cursor.execute(
                "UPDATE password_reset_tokens SET used = 1 WHERE token_id = ?",
                (row.token_id,),
            )
            cursor.execute(
                "UPDATE users "
                "SET password_hash = ?, must_change_password = 0, "
                "failed_attempts = 0, locked_until = NULL "
                "WHERE user_id = ?",
                (generate_password_hash(new_password), row.user_id),
            )
            conn.commit()
        except InvalidResetTokenError:
            raise
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

        ActivityLogger.log(row.user_id, "password_reset_completed")
        return row.user_id