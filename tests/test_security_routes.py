"""NFR-2 / TC-37: route-wide authorization and CSRF verification.

Every route registered on the Flask app is exercised automatically, so a route
added later without protection makes these tests fail.

URLs are built from each rule's own converters (int, any(...), uuid ...) and
verified with the URL map, so a 404 coming from the router can never be
mistaken for "blocked".
"""
import re
from urllib.parse import urlparse

import pytest
from werkzeug.exceptions import HTTPException
from werkzeug.routing import AnyConverter, IntegerConverter, RequestRedirect, UUIDConverter

from app import create_app

PUBLIC_ENDPOINTS = {
    "static",
    "auth.login",
    "auth.register",
    "auth.request_reset",
    "auth.reset_password",
    "auth.logout",
    "language.switch",
}
WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
REDIRECTS = (301, 302, 303, 307, 308)


@pytest.fixture
def app():
    return create_app("testing")


@pytest.fixture
def client(app):
    with app.test_client() as test_client:
        yield test_client


def _sample(converter):
    if isinstance(converter, AnyConverter):
        inner = converter.regex[3:-1]
        options = [re.sub(r"\\(.)", r"\1", part) for part in inner.split("|")]
        return options[0]
    if isinstance(converter, IntegerConverter):
        return "1"
    if isinstance(converter, UUIDConverter):
        return "00000000-0000-0000-0000-000000000001"
    return "1"


def _path(app, rule):
    converters = getattr(rule, "_converters", {})
    values = {name: _sample(converters.get(name)) for name in rule.arguments}
    try:
        return app.url_map.bind("localhost").build(rule.endpoint, values)
    except Exception:
        return re.sub(r"<[^>]+>", "1", rule.rule)


def _resolves(app, endpoint, method, path):
    adapter = app.url_map.bind("localhost")
    try:
        matched, _ = adapter.match(path, method=method)
    except RequestRedirect:
        return True
    except HTTPException:
        return False
    return matched == endpoint


def _routes(app, skip=()):
    found, unresolved = [], []
    for rule in app.url_map.iter_rules():
        if rule.endpoint in skip:
            continue
        path = _path(app, rule)
        for method in sorted(rule.methods - {"HEAD", "OPTIONS"}):
            item = (rule.endpoint, method, path)
            if _resolves(app, rule.endpoint, method, path):
                found.append(item)
            else:
                unresolved.append(f"{method} {path} ({rule.endpoint}) [{rule.rule}]")
    return found, unresolved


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


def _blocked(resp):
    if resp.status_code in (401, 403):
        return True
    if resp.status_code in REDIRECTS:
        path = urlparse(resp.headers.get("Location", "")).path
        return path.startswith("/login") or path == "/"
    return False


def test_nfr2_every_protected_route_rejects_anonymous_users(app, client):
    field, token = _csrf(client)  # valid CSRF token, so only authorization is tested
    routes, unresolved = _routes(app, skip=PUBLIC_ENDPOINTS)
    assert not unresolved, "could not build a matching URL for:\n" + "\n".join(unresolved)
    assert len(routes) >= 10, "route discovery found too few routes"
    leaks = []
    for endpoint, method, path in routes:
        if method == "GET":
            resp = client.get(path)
        else:
            resp = client.open(
                path,
                method=method,
                data={field: token},
                headers={"X-CSRFToken": token, "X-CSRF-Token": token},
            )
        if not _blocked(resp):
            leaks.append(f"{method} {path} ({endpoint}) -> {resp.status_code}")
    print(f"NFR-2 anonymous: {len(routes) - len(leaks)}/{len(routes)} blocked")
    assert not leaks, "routes reachable without login:\n" + "\n".join(leaks)


def test_tc37_every_post_route_rejects_missing_csrf(app, client):
    routes, unresolved = _routes(app, skip={"static"})
    assert not unresolved, "could not build a matching URL for:\n" + "\n".join(unresolved)
    routes = [r for r in routes if r[1] in WRITE_METHODS]
    assert len(routes) >= 5, "route discovery found too few state-changing routes"
    accepted = []
    statuses = {}
    for endpoint, method, path in routes:
        resp = client.open(path, method=method, data={"probe": "1"})
        statuses[resp.status_code] = statuses.get(resp.status_code, 0) + 1
        if resp.status_code not in (400, 403):
            accepted.append(f"{method} {path} ({endpoint}) -> {resp.status_code}")
    print(f"TC-37 csrf: {len(routes) - len(accepted)}/{len(routes)} rejected {statuses}")
    assert not accepted, "state-changing routes accepted a request without CSRF token:\n" + "\n".join(accepted)