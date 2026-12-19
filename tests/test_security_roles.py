"""NFR-2: a logged-in user of the wrong role is blocked on every role-guarded route.

Only GET routes are covered: a POST without a CSRF token is rejected before the
role check runs, so POST routes are covered by the CSRF test instead.
"""
import re

import pytest

from app import create_app

REDIRECTS = (301, 302, 303, 307, 308)


@pytest.fixture
def app():
    return create_app("testing")


@pytest.fixture
def client(app):
    with app.test_client() as test_client:
        yield test_client


def _roles_of(view):
    roles = getattr(view, "allowed_roles", None)
    if not roles:
        return set()
    if isinstance(roles, str):
        return {roles}
    return set(roles)


def _guarded_get_routes(app):
    found = {}
    for rule in app.url_map.iter_rules():
        if "GET" not in rule.methods:
            continue
        roles = _roles_of(app.view_functions.get(rule.endpoint))
        if roles:
            found[rule.endpoint] = (roles, re.sub(r"<[^>]+>", "1", rule.rule))
    return found


def _login_as(client, role):
    with client.session_transaction() as sess:
        sess["user_id"] = 1
        sess["role"] = role
        sess["lang"] = "en"
        sess["full_name"] = "Role Probe"
        sess["must_change_password"] = False


def test_nfr2_cross_role_access_is_blocked(app):
    guarded = _guarded_get_routes(app)
    assert len(guarded) >= 5, "too few role-guarded GET routes discovered"
    every_role = set()
    for roles, _ in guarded.values():
        every_role |= roles
    attempts = 0
    leaks = []
    for endpoint, (roles, path) in sorted(guarded.items()):
        for wrong_role in sorted(every_role - roles):
            client = app.test_client()
            _login_as(client, wrong_role)
            resp = client.get(path)
            attempts += 1
            if resp.status_code not in (401, 403) + REDIRECTS:
                leaks.append(f"{wrong_role} -> GET {path} ({endpoint}) -> {resp.status_code}")
    assert attempts > 0
    print(f"NFR-2 cross-role: {attempts - len(leaks)}/{attempts} blocked")
    assert not leaks, "wrong-role requests were served:\n" + "\n".join(leaks)