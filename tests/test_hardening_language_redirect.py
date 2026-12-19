"""Hardening (FR-5): the language switch must not be usable as an open redirect."""
import re
from urllib.parse import urlparse

import pytest

from app import create_app

PAYLOADS = [
    "//evil.example",
    "/\\evil.example",
    "https://evil.example",
    "javascript:alert(1)",
    "/\tevil.example",
    "http:evil.example",
]
REDIRECTS = (301, 302, 303, 307, 308)


@pytest.fixture
def client():
    app = create_app("testing")
    with app.test_client() as test_client:
        yield test_client


def _csrf(client):
    html = client.get("/login").get_data(as_text=True)
    field = "csrf_token"
    match = re.search(r'name=["\']([^"\']*csrf[^"\']*)["\']', html, re.I)
    if match:
        field = match.group(1)
    token = None
    with client.session_transaction() as sess:
        for key, value in sess.items():
            if "csrf" in key.lower() and isinstance(value, str):
                token = value
    if token is None:
        tag = re.search(r"<input[^>]*csrf[^>]*>", html, re.I)
        value = re.search(r'value=["\']([^"\']+)["\']', tag.group(0)) if tag else None
        token = value.group(1) if value else None
    assert token, "could not obtain a CSRF token from /login"
    return field, token


def _switch_rule(app):
    for rule in app.url_map.iter_rules():
        if rule.endpoint == "language.switch":
            return rule
    pytest.fail("endpoint language.switch not found")


def _is_local(location):
    if not location:
        return True
    parsed = urlparse(location)
    if parsed.scheme not in ("", "http") or parsed.netloc not in ("", "localhost"):
        return False
    if location.startswith(("//", "/\\")):
        return False
    return "evil.example" not in location


@pytest.mark.parametrize("payload", PAYLOADS)
def test_open_redirect_payload_is_rejected(client, payload):
    rule = _switch_rule(client.application)
    path = re.sub(r"<[^>]+>", "ar", rule.rule)
    methods = rule.methods - {"HEAD", "OPTIONS"}
    if "GET" in methods:
        resp = client.get(path, query_string={"lang": "ar", "next": payload})
    else:
        field, token = _csrf(client)
        resp = client.post(
            path,
            query_string={"lang": "ar", "next": payload},
            data={"lang": "ar", "next": payload, field: token},
        )
    assert resp.status_code < 500
    if resp.status_code in REDIRECTS:
        assert _is_local(resp.headers.get("Location", "")), resp.headers.get("Location")