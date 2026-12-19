import hashlib
import uuid
from datetime import date, datetime, timedelta

import pytest
from flask import url_for
from werkzeug.security import check_password_hash

from app import create_app
from config import config_by_name
from models import db
from models.errors import InvalidResetTokenError
from models.password_reset_token import PasswordResetToken
from models.user import InvalidCredentialsError, User

PASSWORD = "OldPassword123!"
NEW_PASSWORD = "NewPassword456!"


@pytest.fixture
def security_user():
    email = "sec_" + uuid.uuid4().hex[:8] + "@test.com"
    user_id = User.register_patient(
        "Security Tester", email, PASSWORD, None, date(1995, 3, 10), "Male"
    )
    yield email, user_id
    db.execute("DELETE FROM password_reset_tokens WHERE user_id = ?", (user_id,))
    db.execute("DELETE FROM activity_logs WHERE user_id = ?", (user_id,))
    db.execute("DELETE FROM patients WHERE user_id = ?", (user_id,))
    db.execute("DELETE FROM users WHERE user_id = ?", (user_id,))


def _set_csrf(client, token="sec-csrf-token"):
    with client.session_transaction() as s:
        s["csrf_token"] = token
    return token


# ---------- NFR-2: Password hashing & no plaintext ----------

def test_nfr2_all_passwords_in_db_are_hashed(security_user):
    _, user_id = security_user
    rows = db.query("SELECT email, password_hash FROM users")
    assert rows
    known_demo = {"Admin@123", "Recep@123", "Doctor@123", "Patient@123", PASSWORD}
    for row in rows:
        pw_hash = row.password_hash
        assert pw_hash not in known_demo
        assert pw_hash.startswith(("pbkdf2:", "scrypt:"))
    own_hash = db.query(
        "SELECT password_hash FROM users WHERE user_id = ?", (user_id,)
    )[0][0]
    assert check_password_hash(own_hash, PASSWORD)


# ---------- UC-05 / TC-08: Password reset security ----------

def test_tc08_token_is_stored_as_sha256_hash_only(security_user):
    _, user_id = security_user
    raw_token = PasswordResetToken.generate(user_id)
    expected_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    rows = db.query(
        "SELECT token_hash, used FROM password_reset_tokens WHERE user_id = ?",
        (user_id,),
    )
    assert len(rows) == 1
    assert rows[0].token_hash != raw_token
    assert rows[0].token_hash == expected_hash
    assert len(rows[0].token_hash) == 64
    assert not rows[0].used


def test_tc08_reset_token_works_once_and_rejects_reuse_and_expiry(security_user):
    email, user_id = security_user
    raw_token = PasswordResetToken.generate(user_id)

    # First use succeeds and clears any lockout
    db.execute(
        "UPDATE users SET failed_attempts = 4, locked_until = ? WHERE user_id = ?",
        (datetime.now() + timedelta(minutes=2), user_id),
    )
    PasswordResetToken.consume_and_reset_password(raw_token, NEW_PASSWORD)
    assert User.authenticate(email, NEW_PASSWORD).user_id == user_id
    with pytest.raises(InvalidCredentialsError):
        User.authenticate(email, PASSWORD)

    # Reuse must fail
    with pytest.raises(InvalidResetTokenError):
        PasswordResetToken.consume_and_reset_password(raw_token, "AnotherPass789!")

    # Expired token must fail
    expired_token = PasswordResetToken.generate(user_id, expiry_minutes=-5)
    with pytest.raises(InvalidResetTokenError):
        PasswordResetToken.consume_and_reset_password(expired_token, "AnotherPass789!")


def test_tc08_inactive_user_cannot_reset_password(security_user):
    _, user_id = security_user
    raw_token = PasswordResetToken.generate(user_id)
    db.execute("UPDATE users SET is_active = 0 WHERE user_id = ?", (user_id,))
    with pytest.raises(InvalidResetTokenError):
        PasswordResetToken.consume_and_reset_password(raw_token, NEW_PASSWORD)


def test_tc08_forgot_password_gives_generic_response_and_logs_no_token(security_user):
    email, user_id = security_user
    app = create_app("testing")
    client = app.test_client()

    t1 = _set_csrf(client)
    resp_known = client.post(
        "/forgot-password",
        data={"csrf_token": t1, "email": email},
        follow_redirects=True,
    )
    t2 = _set_csrf(client)
    resp_unknown = client.post(
        "/forgot-password",
        data={"csrf_token": t2, "email": "missing_" + uuid.uuid4().hex[:6] + "@test.com"},
        follow_redirects=True,
    )
    assert resp_known.status_code == 200
    assert resp_unknown.status_code == 200
    assert "If an active account exists" in resp_known.get_data(as_text=True)
    assert "If an active account exists" in resp_unknown.get_data(as_text=True)

    logs = db.query(
        "SELECT action, details FROM activity_logs WHERE user_id = ?", (user_id,)
    )
    for row in logs:
        text = (row.details or "")
        assert PASSWORD not in text


def test_tc08_reset_page_sets_no_referrer_and_no_store(security_user):
    _, user_id = security_user
    raw_token = PasswordResetToken.generate(user_id)
    app = create_app("testing")
    client = app.test_client()

    resp = client.get(f"/reset-password/{raw_token}")
    assert resp.status_code == 200
    assert resp.headers.get("Referrer-Policy") == "no-referrer"
    assert "no-store" in resp.headers.get("Cache-Control", "")


# ---------- TC-05: Forced password change ----------

def test_tc05_must_change_password_blocks_dashboard_until_changed(security_user):
    email, user_id = security_user
    db.execute("UPDATE users SET must_change_password = 1 WHERE user_id = ?", (user_id,))

    app = create_app("testing")
    client = app.test_client()
    token = _set_csrf(client)

    resp = client.post(
        "/login",
        data={"csrf_token": token, "email": email, "password": PASSWORD},
    )
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/change-password")

    # Trying to jump directly to protected routes is blocked
    for path in ("/", "/patient/dashboard", "/doctors"):
        r = client.get(path)
        if r.status_code != 404:
            assert r.status_code == 302
            assert r.headers["Location"].endswith("/change-password")

    # Reusing the same password fails
    token = _set_csrf(client)
    same_resp = client.post(
        "/change-password",
        data={
            "csrf_token": token,
            "current_password": PASSWORD,
            "new_password": PASSWORD,
            "confirm_password": PASSWORD,
        },
    )
    assert "different from your current password" in same_resp.get_data(as_text=True)

    # Wrong current password fails
    token = _set_csrf(client)
    wrong_resp = client.post(
        "/change-password",
        data={
            "csrf_token": token,
            "current_password": "WrongPassword1!",
            "new_password": NEW_PASSWORD,
            "confirm_password": NEW_PASSWORD,
        },
    )
    assert "Current password is incorrect" in wrong_resp.get_data(as_text=True)

    # Valid change clears flag and allows normal access
    token = _set_csrf(client)
    ok_resp = client.post(
        "/change-password",
        data={
            "csrf_token": token,
            "current_password": PASSWORD,
            "new_password": NEW_PASSWORD,
            "confirm_password": NEW_PASSWORD,
        },
    )
    assert ok_resp.status_code == 302
    flag = db.query(
        "SELECT must_change_password FROM users WHERE user_id = ?", (user_id,)
    )[0][0]
    assert not flag
    with client.session_transaction() as s:
        assert s["must_change_password"] is False


# ---------- TC-37: CSRF protection & SQL injection ----------

@pytest.mark.parametrize("path", [
    "/login",
    "/register",
    "/forgot-password",
    "/logout",
    "/language",
    "/change-password",
])
def test_tc37_post_without_csrf_is_rejected(path):
    app = create_app("testing")
    client = app.test_client()
    resp = client.post(path, data={"email": "x@y.com"})
    assert resp.status_code == 400


def test_tc37_sql_injection_payloads_do_not_bypass_login_or_drop_tables():
    app = create_app("testing")
    client = app.test_client()
    before_max = db.query("SELECT ISNULL(MAX(log_id), 0) FROM activity_logs")[0][0]
    before_count = db.query("SELECT COUNT(*) FROM users")[0][0]

    payloads = [
        "' OR '1'='1' --",
        "admin@clinic.com' --",
        "x@y.com'; DROP TABLE users; --",
    ]
    try:
        for payload in payloads:
            token = _set_csrf(client)
            resp = client.post(
                "/login",
                data={"csrf_token": token, "email": payload, "password": "anything"},
            )
            assert resp.status_code == 200
            with client.session_transaction() as s:
                assert "user_id" not in s
        after_count = db.query("SELECT COUNT(*) FROM users")[0][0]
        assert after_count == before_count
    finally:
        db.execute(
            "DELETE FROM activity_logs "
            "WHERE log_id > ? AND user_id IS NULL AND action = 'login_failed'",
            (before_max,),
        )


# ---------- NFR-2: Cookie flags & security headers ----------

def test_nfr2_session_cookie_flags_and_headers():
    prod = config_by_name["production"]
    assert prod.SESSION_COOKIE_HTTPONLY is True
    assert prod.SESSION_COOKIE_SAMESITE == "Lax"
    assert prod.SESSION_COOKIE_SECURE is True

    app = create_app("testing")
    client = app.test_client()
    resp = client.get("/login")
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"


# ---------- TC-09: RBAC on real application routes ----------

@pytest.mark.parametrize("role, forbidden_endpoints", [
    ("patient", ["admin.dashboard", "receptionist.appointment_list", "schedule.view", "medical_history.my_patients"]),
    ("doctor", ["admin.dashboard", "receptionist.appointment_list", "patient.dashboard", "medical_history.mine"]),
    ("receptionist", ["admin.dashboard", "schedule.view", "patient.dashboard", "medical_history.my_patients"]),
    ("admin", ["receptionist.appointment_list", "schedule.view", "patient.dashboard", "medical_history.mine"]),
])
def test_tc09_rbac_blocks_cross_role_access(role, forbidden_endpoints):
    app = create_app("testing")
    client = app.test_client()
    with client.session_transaction() as s:
        s["user_id"] = 1
        s["role"] = role

    with app.test_request_context():
        urls = [url_for(ep) for ep in forbidden_endpoints if ep in app.view_functions]

    assert urls, f"No matching endpoints found for role {role}"
    for url in urls:
        resp = client.get(url)
        assert resp.status_code == 403, f"Expected 403 for role={role} on {url}, got {resp.status_code}"


def test_tc08_http_reset_password_end_to_end(security_user):
    email, user_id = security_user
    raw_token = PasswordResetToken.generate(user_id)
    app = create_app("testing")
    client = app.test_client()

    token = _set_csrf(client)
    short_resp = client.post(
        f"/reset-password/{raw_token}",
        data={"csrf_token": token, "password": "short", "confirm_password": "short"},
    )
    assert short_resp.status_code == 200
    assert "at least 8 characters" in short_resp.get_data(as_text=True)

    token = _set_csrf(client)
    ok_resp = client.post(
        f"/reset-password/{raw_token}",
        data={"csrf_token": token, "password": NEW_PASSWORD, "confirm_password": NEW_PASSWORD},
        follow_redirects=True,
    )
    assert ok_resp.status_code == 200
    assert "password has been reset" in ok_resp.get_data(as_text=True).lower()

    reuse_resp = client.get(f"/reset-password/{raw_token}", follow_redirects=True)
    assert "invalid or has expired" in reuse_resp.get_data(as_text=True).lower()
    assert User.authenticate(email, NEW_PASSWORD).user_id == user_id


def test_nfr2_csrf_token_rotates_after_password_change(security_user):
    email, _ = security_user
    app = create_app("testing")
    client = app.test_client()

    token = _set_csrf(client, "initial-csrf")
    client.post("/login", data={"csrf_token": token, "email": email, "password": PASSWORD})

    old_csrf = _set_csrf(client, "before-change-csrf")
    resp = client.post(
        "/change-password",
        data={
            "csrf_token": old_csrf,
            "current_password": PASSWORD,
            "new_password": NEW_PASSWORD,
            "confirm_password": NEW_PASSWORD,
        },
    )
    assert resp.status_code == 302
    with client.session_transaction() as s:
        assert s.get("csrf_token") != old_csrf


def test_wsgi_entrypoint_creates_app():
    import wsgi
    assert wsgi.app is not None
    assert "auth.login" in wsgi.app.view_functions
