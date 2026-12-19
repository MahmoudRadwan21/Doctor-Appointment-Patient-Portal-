import uuid
from datetime import date

import pytest
from flask import Blueprint

from app import create_app
from models import db
from models.user import AccountInactiveError, AccountLockedError, InvalidCredentialsError, User
from utils.decorators import role_required

PASSWORD = "password123"


@pytest.fixture
def registered_user():
    email = "auth_" + uuid.uuid4().hex[:8] + "@test.com"
    user_id = User.register_patient(
        "Auth Tester", email, PASSWORD, None, date(2000, 1, 1), "Male"
    )
    yield email, user_id
    db.execute("DELETE FROM activity_logs WHERE user_id = ?", (user_id,))
    db.execute("DELETE FROM patients WHERE user_id = ?", (user_id,))
    db.execute("DELETE FROM users WHERE user_id = ?", (user_id,))


def count_null_login_failures():
    rows = db.query(
        "SELECT COUNT(*) FROM activity_logs "
        "WHERE user_id IS NULL AND action = 'login_failed'"
    )
    return rows[0][0]


# ---------- TC-03: password rules at registration ----------

def test_tc03_short_password_is_rejected():
    assert User.check_password_rules("abc1234", "abc1234") == "password_too_short"


def test_tc03_password_of_minimum_length_is_accepted():
    assert User.check_password_rules("abcd1234", "abcd1234") is None


def test_tc03_confirmation_mismatch_is_rejected():
    assert User.check_password_rules("password123", "password124") == "password_mismatch"


def test_tc03_register_form_does_not_create_user_when_password_is_short():
    app = create_app("testing")
    client = app.test_client()
    email = "short_" + uuid.uuid4().hex[:8] + "@test.com"
    with client.session_transaction() as s:
        s["csrf_token"] = "abc"
    response = client.post("/register", data={
        "csrf_token": "abc",
        "full_name": "Short Password",
        "email": email,
        "phone": "",
        "date_of_birth": "2000-01-01",
        "gender": "Male",
        "password": "short",
        "confirm_password": "short",
        "consent": "on",
    })
    assert response.status_code == 200
    assert "at least 8 characters" in response.get_data(as_text=True)
    assert User.find_by_email(email) is None


# ---------- TC-06: progressive lockout ----------

@pytest.mark.parametrize("failures, expected", [
    (1, 0), (2, 0), (3, 0),
    (4, 10), (5, 30), (6, 60),
    (7, 300), (10, 300),
])
def test_tc06_lock_duration_grows_and_is_capped(failures, expected):
    assert User.lock_seconds(failures) == expected


def test_tc06_fourth_wrong_password_locks_the_account(registered_user):
    email, user_id = registered_user
    for _ in range(3):
        with pytest.raises(InvalidCredentialsError):
            User.authenticate(email, "wrong-password")
    with pytest.raises(AccountLockedError):
        User.authenticate(email, "wrong-password")
    locked_until = db.query(
        "SELECT locked_until FROM users WHERE user_id = ?", (user_id,)
    )[0][0]
    assert locked_until is not None


def test_tc06_correct_password_is_refused_while_locked(registered_user):
    email, _ = registered_user
    for _ in range(4):
        try:
            User.authenticate(email, "wrong-password")
        except (InvalidCredentialsError, AccountLockedError):
            pass
    with pytest.raises(AccountLockedError):
        User.authenticate(email, PASSWORD)


def test_tc06_successful_login_resets_the_counter(registered_user):
    email, user_id = registered_user
    for _ in range(2):
        with pytest.raises(InvalidCredentialsError):
            User.authenticate(email, "wrong-password")
    User.authenticate(email, PASSWORD)
    failed = db.query(
        "SELECT failed_attempts FROM users WHERE user_id = ?", (user_id,)
    )[0][0]
    assert failed == 0


def test_tc06_unknown_email_gives_generic_error_and_is_logged_without_user():
    before_max = db.query("SELECT ISNULL(MAX(log_id), 0) FROM activity_logs")[0][0]
    before = count_null_login_failures()
    try:
        with pytest.raises(InvalidCredentialsError):
            User.authenticate("nobody_" + uuid.uuid4().hex[:8] + "@test.com", "x")
        assert count_null_login_failures() == before + 1
    finally:
        db.execute(
            "DELETE FROM activity_logs "
            "WHERE log_id > ? AND user_id IS NULL AND action = 'login_failed'",
            (before_max,),
        )


# ---------- TC-09: role-based access control ----------

def make_client_with_doctor_page():
    app = create_app("testing")
    bp = Blueprint("tc09", __name__)

    @bp.route("/_tc09/doctor-only")
    @role_required("doctor")
    def doctor_only():
        return "doctor page"

    app.register_blueprint(bp)
    return app.test_client()


def test_tc09_patient_cannot_open_doctor_page():
    client = make_client_with_doctor_page()
    with client.session_transaction() as s:
        s["user_id"] = 1
        s["role"] = "patient"
    assert client.get("/_tc09/doctor-only").status_code == 403


def test_tc09_doctor_can_open_doctor_page():
    client = make_client_with_doctor_page()
    with client.session_transaction() as s:
        s["user_id"] = 1
        s["role"] = "doctor"
    response = client.get("/_tc09/doctor-only")
    assert response.status_code == 200
    assert b"doctor page" in response.data


def test_tc09_visitor_without_login_is_redirected_to_login():
    client = make_client_with_doctor_page()
    response = client.get("/_tc09/doctor-only")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")



def test_deactivated_account_cannot_log_in(registered_user):
    email, user_id = registered_user
    db.execute("UPDATE users SET is_active = 0 WHERE user_id = ?", (user_id,))
    with pytest.raises(AccountInactiveError):
        User.authenticate(email, PASSWORD)


def test_deactivated_account_with_wrong_password_gets_generic_error(registered_user):
    email, user_id = registered_user
    db.execute("UPDATE users SET is_active = 0 WHERE user_id = ?", (user_id,))
    with pytest.raises(InvalidCredentialsError):
        User.authenticate(email, "wrong-password")


def test_reactivated_account_can_log_in_again(registered_user):
    email, user_id = registered_user
    db.execute("UPDATE users SET is_active = 0 WHERE user_id = ?", (user_id,))
    db.execute("UPDATE users SET is_active = 1 WHERE user_id = ?", (user_id,))
    assert User.authenticate(email, PASSWORD).user_id == user_id