from abc import ABC, abstractmethod
import logging
import smtplib
from email.message import EmailMessage

logger = logging.getLogger(__name__)


class EmailAdapter(ABC):
    """Target interface decoupling application code from email providers."""

    @abstractmethod
    def send(self, to_email, subject, body):
        """Send an email and return True on success, False otherwise."""


class SMTPEmailAdapter(EmailAdapter):
    """Adapter wrapping Python's smtplib.SMTP behind the EmailAdapter interface."""

    def __init__(self, mail_config, smtp_factory=None):
        self.host = mail_config.get("MAIL_HOST", "")
        self.port = int(mail_config.get("MAIL_PORT", 587))
        self.username = mail_config.get("MAIL_USERNAME", "")
        self.password = mail_config.get("MAIL_PASSWORD", "")
        self.sender = mail_config.get("MAIL_FROM", "noreply@clinicportal.local")
        self.use_tls = bool(mail_config.get("MAIL_USE_TLS", True))
        self._smtp_factory = smtp_factory

    def send(self, to_email, subject, body):
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = self.sender
        msg["To"] = to_email
        msg.set_content(body)

        factory = self._smtp_factory or smtplib.SMTP
        try:
            with factory(self.host, self.port, timeout=10) as server:
                if self.use_tls:
                    server.starttls()
                if self.username and self.password:
                    server.login(self.username, self.password)
                server.send_message(msg)
            return True
        except Exception:
            logger.warning("Failed to send email via SMTP.")
            return False


class ConsoleEmailAdapter(EmailAdapter):
    """Fallback adapter used when SMTP delivery is disabled."""

    def __init__(self, debug=False):
        self.debug = debug

    def send(self, to_email, subject, body):
        if self.debug:
            print(f"[DEV] {subject} -> {to_email}\n{body}", flush=True)
        return False


def create_email_adapter(mail_config, debug=False):
    if mail_config.get("MAIL_ENABLED"):
        return SMTPEmailAdapter(mail_config)
    return ConsoleEmailAdapter(debug=debug)


def send_password_reset_email(to_email, reset_url, mail_config, debug=False):
    subject = "Clinic Portal - Password Reset"
    body = (
        "You requested a password reset for your Clinic Portal account.\n\n"
        f"Open this single-use link within 30 minutes:\n{reset_url}\n\n"
        "If you did not request this, you can safely ignore this email."
    )
    adapter = create_email_adapter(mail_config, debug=debug)
    return adapter.send(to_email, subject, body)
