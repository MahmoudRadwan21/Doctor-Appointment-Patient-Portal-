from unittest.mock import MagicMock, patch

import pytest

from models.email_sender import (
    ConsoleEmailAdapter,
    EmailAdapter,
    SMTPEmailAdapter,
    create_email_adapter,
    send_password_reset_email,
)


def _mock_smtp_factory():
    server = MagicMock()
    cm = MagicMock()
    cm.__enter__.return_value = server
    cm.__exit__.return_value = False
    factory = MagicMock(return_value=cm)
    return factory, server


def test_email_adapter_is_abstract():
    with pytest.raises(TypeError):
        EmailAdapter()


def test_create_email_adapter_selects_implementation():
    assert isinstance(create_email_adapter({"MAIL_ENABLED": False}), ConsoleEmailAdapter)
    assert isinstance(create_email_adapter({"MAIL_ENABLED": True}), SMTPEmailAdapter)


def test_console_adapter_respects_debug_flag(capsys):
    quiet = ConsoleEmailAdapter(debug=False)
    assert quiet.send("pat@test.local", "Reset", "https://example/reset") is False
    assert capsys.readouterr().out == ""

    loud = ConsoleEmailAdapter(debug=True)
    assert loud.send("pat@test.local", "Reset", "https://example/reset") is False
    out = capsys.readouterr().out
    assert "pat@test.local" in out
    assert "https://example/reset" in out


def test_smtp_adapter_sends_with_tls_and_auth():
    factory, server = _mock_smtp_factory()
    adapter = SMTPEmailAdapter(
        {
            "MAIL_HOST": "smtp.example.local",
            "MAIL_PORT": 587,
            "MAIL_USERNAME": "mailer",
            "MAIL_PASSWORD": "secret",
            "MAIL_FROM": "clinic@example.local",
            "MAIL_USE_TLS": True,
        },
        smtp_factory=factory,
    )

    assert adapter.send("pat@test.local", "Hello", "Test body") is True
    factory.assert_called_once_with("smtp.example.local", 587, timeout=10)
    server.starttls.assert_called_once()
    server.login.assert_called_once_with("mailer", "secret")
    sent_msg = server.send_message.call_args[0][0]
    assert sent_msg["To"] == "pat@test.local"
    assert sent_msg["From"] == "clinic@example.local"
    assert sent_msg["Subject"] == "Hello"
    assert "Test body" in sent_msg.get_content()


def test_smtp_adapter_skips_tls_and_login_when_not_configured():
    factory, server = _mock_smtp_factory()
    adapter = SMTPEmailAdapter(
        {"MAIL_HOST": "localhost", "MAIL_PORT": 25, "MAIL_USE_TLS": False},
        smtp_factory=factory,
    )

    assert adapter.send("pat@test.local", "Ping", "Body") is True
    server.starttls.assert_not_called()
    server.login.assert_not_called()
    server.send_message.assert_called_once()


def test_smtp_adapter_handles_errors_gracefully():
    factory = MagicMock(side_effect=OSError("connection refused"))
    adapter = SMTPEmailAdapter({"MAIL_HOST": "bad.local"}, smtp_factory=factory)
    assert adapter.send("pat@test.local", "Fail", "Body") is False


def test_send_password_reset_email_uses_smtp_adapter():
    factory, server = _mock_smtp_factory()
    cfg = {"MAIL_ENABLED": True, "MAIL_HOST": "smtp.example.local", "MAIL_USE_TLS": True}
    with patch("models.email_sender.smtplib.SMTP", factory):
        ok = send_password_reset_email("pat@test.local", "https://clinic/reset/abc", cfg)
    assert ok is True
    sent_msg = server.send_message.call_args[0][0]
    assert "https://clinic/reset/abc" in sent_msg.get_content()
