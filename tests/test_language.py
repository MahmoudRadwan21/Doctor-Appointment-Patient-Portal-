import uuid
from datetime import date

import pytest

from app import create_app
from models import db
from models.user import User
from utils.translation import TRANSLATIONS

PASSWORD = "password123"


@pytest.fixture
def lang_user():
    email = "lang_" + uuid.uuid4().hex[:8] + "@test.com"
    user_id = User.register_patient(
        "Lang Tester", email, PASSWORD, None, date(1998, 6, 15), "Female"
    )
    yield email, user_id
    db.execute("DELETE FROM activity_logs WHERE user_id = ?", (user_id,))
    db.execute("DELETE FROM patients WHERE user_id = ?", (user_id,))
    db.execute("DELETE FROM users WHERE user_id = ?", (user_id,))


def _set_csrf(client, token="test-csrf"):
    with client.session_transaction() as s:
        s["csrf_token"] = token
    return token


def test_guest_switch_to_arabic_renders_rtl():
    app = create_app("testing")
    client = app.test_client()
    token = _set_csrf(client)

    resp = client.post(
        "/language",
        data={"csrf_token": token, "lang": "ar", "next": "/login"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert 'lang="ar"' in html
    assert 'dir="rtl"' in html
    assert "تسجيل الدخول" in html


def test_tc10_language_persists_in_db_across_login(lang_user):
    email, user_id = lang_user
    app = create_app("testing")
    client = app.test_client()
    token = _set_csrf(client)

    client.post(
        "/login",
        data={"csrf_token": token, "email": email, "password": PASSWORD},
    )
    token = _set_csrf(client)
    resp = client.post(
        "/language",
        data={"csrf_token": token, "lang": "ar", "next": "/login"},
    )
    assert resp.status_code == 302
    saved = db.query(
        "SELECT preferred_language FROM users WHERE user_id = ?", (user_id,)
    )[0][0]
    assert saved == "ar"

    token = _set_csrf(client)
    client.post("/logout", data={"csrf_token": token})

    token = _set_csrf(client)
    client.post(
        "/login",
        data={"csrf_token": token, "email": email, "password": PASSWORD},
    )
    with client.session_transaction() as s:
        assert s["lang"] == "ar"


def test_invalid_language_returns_400():
    app = create_app("testing")
    client = app.test_client()
    token = _set_csrf(client)
    resp = client.post(
        "/language",
        data={"csrf_token": token, "lang": "fr", "next": "/login"},
    )
    assert resp.status_code == 400


def test_language_blocks_external_open_redirect():
    app = create_app("testing")
    client = app.test_client()
    token = _set_csrf(client)
    resp = client.post(
        "/language",
        data={"csrf_token": token, "lang": "en", "next": "https://evil.example/phish"},
    )
    assert resp.status_code == 302
    assert "evil.example" not in resp.headers["Location"]


def test_tc39_all_english_keys_have_arabic_translations():
    en_keys = set(TRANSLATIONS.get("en", {}).keys())
    ar_keys = set(TRANSLATIONS.get("ar", {}).keys())
    missing_in_ar = sorted(en_keys - ar_keys)
    assert not missing_in_ar, f"Missing Arabic translation keys: {missing_in_ar}"