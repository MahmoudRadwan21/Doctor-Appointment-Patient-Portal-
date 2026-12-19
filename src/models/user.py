import math
from datetime import datetime, timedelta

import pyodbc
from werkzeug.security import check_password_hash, generate_password_hash

from models import db
from models.activity_logger import ActivityLogger

MIN_PASSWORD_LENGTH = 8
LOCK_SECONDS = {4: 10, 5: 30, 6: 60}
MAX_LOCK_SECONDS = 300
ALLOWED_LANGUAGES = ("en", "ar")


from werkzeug.security import check_password_hash as _cph, generate_password_hash as _gph

_DUMMY_HASH = _gph("not-a-real-password")


class InvalidCredentialsError(Exception):
    pass


class EmailAlreadyUsedError(Exception):
    pass


class AccountLockedError(Exception):
    def __init__(self, seconds):
        super().__init__(f"Account locked for {seconds} seconds")
        self.seconds = seconds


class AccountInactiveError(Exception):
    pass


class User:
    @staticmethod
    def check_password_rules(password, confirm):
        if len(password) < MIN_PASSWORD_LENGTH:
            return "password_too_short"
        if password != confirm:
            return "password_mismatch"
        return None

    @staticmethod
    def lock_seconds(failed_attempts):
        if failed_attempts < 4:
            return 0
        return LOCK_SECONDS.get(failed_attempts, MAX_LOCK_SECONDS)

    @staticmethod
    def find_by_email(email):
        rows = db.query(
            "SELECT user_id, full_name, email, password_hash, role, preferred_language, "
            "failed_attempts, locked_until, must_change_password, is_active "
            "FROM users WHERE email = ?",
            (email.strip().lower(),),
        )
        return rows[0] if rows else None

    @staticmethod
    def find_by_id(user_id):
        rows = db.query(
            "SELECT user_id, full_name, email, password_hash, role, preferred_language, "
            "failed_attempts, locked_until, must_change_password, is_active "
            "FROM users WHERE user_id = ?",
            (user_id,),
        )
        return rows[0] if rows else None

    @staticmethod
    def set_preferred_language(user_id, lang):
        if lang not in ALLOWED_LANGUAGES:
            raise ValueError(f"Unsupported language: {lang}")
        db.execute(
            "UPDATE users SET preferred_language = ? WHERE user_id = ?",
            (lang, user_id),
        )

    @staticmethod
    def create(cursor, full_name, email, password, role, must_change_password=False):
        cursor.execute(
            "INSERT INTO users (full_name, email, password_hash, role, must_change_password) "
            "OUTPUT INSERTED.user_id VALUES (?, ?, ?, ?, ?)",
            (
                full_name.strip(),
                email.strip().lower(),
                generate_password_hash(password),
                role,
                1 if must_change_password else 0,
            ),
        )
        return cursor.fetchone()[0]

    @staticmethod
    def register_patient(
        full_name,
        email,
        password,
        phone,
        date_of_birth,
        gender,
        must_change_password=False,
    ):
        conn = db.get_connection()
        try:
            cursor = conn.cursor()
            user_id = User.create(
                cursor,
                full_name,
                email,
                password,
                "patient",
                must_change_password=must_change_password,
            )
            cursor.execute(
                "INSERT INTO patients (user_id, phone, date_of_birth, gender, consent_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (user_id, phone, date_of_birth, gender, datetime.now()),
            )
            conn.commit()
            return user_id
        except pyodbc.IntegrityError:
            conn.rollback()
            if User.find_by_email(email):
                raise EmailAlreadyUsedError()
            raise
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def authenticate(email, password):
        user = User.find_by_email(email)
        if user is None:
            _cph(_DUMMY_HASH, password or "")  # same hashing cost for unknown e-mails
            ActivityLogger.log(None, "login_failed", "unknown email")
            raise InvalidCredentialsError()

        now = datetime.now()
        if user.locked_until is not None and user.locked_until > now:
            remaining = math.ceil((user.locked_until - now).total_seconds())
            raise AccountLockedError(remaining)

        if not check_password_hash(user.password_hash, password):
            seconds = User.register_failed_attempt(user.user_id)
            if seconds:
                raise AccountLockedError(seconds)
            raise InvalidCredentialsError()

        if not user.is_active:
            raise AccountInactiveError()

        User.reset_attempts(user.user_id)
        ActivityLogger.log(user.user_id, "login_success")
        return user

    @staticmethod
    def register_failed_attempt(user_id):
        db.execute(
            "UPDATE users SET failed_attempts = failed_attempts + 1 WHERE user_id = ?",
            (user_id,),
        )
        rows = db.query(
            "SELECT failed_attempts FROM users WHERE user_id = ?", (user_id,)
        )
        attempts = rows[0].failed_attempts
        seconds = User.lock_seconds(attempts)
        if seconds:
            locked_until = datetime.now() + timedelta(seconds=seconds)
            db.execute(
                "UPDATE users SET locked_until = ? WHERE user_id = ?",
                (locked_until, user_id),
            )
            ActivityLogger.log(
                user_id,
                "account_locked",
                f"locked for {seconds} seconds after {attempts} failed attempts",
            )
        return seconds

    @staticmethod
    def reset_attempts(user_id):
        db.execute(
            "UPDATE users SET failed_attempts = 0, locked_until = NULL WHERE user_id = ?",
            (user_id,),
        )

    @staticmethod
    def change_password(user_id, new_password):
        db.execute(
            "UPDATE users SET password_hash = ?, must_change_password = 0 WHERE user_id = ?",
            (generate_password_hash(new_password), user_id),
        )
        ActivityLogger.log(user_id, "password_changed")