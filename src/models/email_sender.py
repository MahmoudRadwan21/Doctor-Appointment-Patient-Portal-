import logging
import smtplib
from email.message import EmailMessage

logger = logging.getLogger(__name__)


def send_password_reset_email(to_email, reset_url, mail_config, debug=False):
    if not mail_config.get("MAIL_ENABLED"):
        if debug:
            print(f"[DEV] Password reset link for {to_email}: {reset_url}", flush=True)
        return False

    host = mail_config.get("MAIL_HOST", "")
    port = int(mail_config.get("MAIL_PORT", 587))
    username = mail_config.get("MAIL_USERNAME", "")
    password = mail_config.get("MAIL_PASSWORD", "")
    sender = mail_config.get("MAIL_FROM", "noreply@clinicportal.local")
    use_tls = bool(mail_config.get("MAIL_USE_TLS", True))

    msg = EmailMessage()
    msg["Subject"] = "Clinic Portal - Password Reset"
    msg["From"] = sender
    msg["To"] = to_email
    msg.set_content(
        "You requested a password reset for your Clinic Portal account.\n\n"
        f"Open this single-use link within 30 minutes:\n{reset_url}\n\n"
        "If you did not request this, you can safely ignore this email."
    )

    try:
        with smtplib.SMTP(host, port, timeout=10) as server:
            if use_tls:
                server.starttls()
            if username and password:
                server.login(username, password)
            server.send_message(msg)
        return True
    except Exception:
        logger.warning("Failed to send password reset email.")
        return False