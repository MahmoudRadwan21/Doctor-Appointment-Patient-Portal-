"""Hardening: password-reset links must be built from PUBLIC_BASE_URL.

A forged Host header must never end up inside an emailed reset link
(Host header injection / password-reset poisoning).
"""
import pytest

from app import create_app
from controllers.auth import auth_controller

@pytest.fixture
def client():
    app = create_app("testing")
    with app.test_client() as test_client:
        yield test_client


def test_reset_link_uses_public_base_url_not_host_header(client, monkeypatch):
    app = client.application
    app.config["PUBLIC_BASE_URL"] = "https://clinic.example"
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://clinic.example")
    with app.test_request_context("/forgot-password", base_url="http://evil.example"):
        link = auth_controller._reset_link("abc123")
    assert link.startswith("https://clinic.example")
    assert "evil.example" not in link
    assert "abc123" in link