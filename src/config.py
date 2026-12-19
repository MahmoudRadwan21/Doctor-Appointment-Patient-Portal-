from datetime import timedelta
import os

from dotenv import load_dotenv

load_dotenv()


class Config:
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=int(os.getenv("SESSION_IDLE_MINUTES", "30")))
    MAX_CONTENT_LENGTH = 1024 * 1024
    PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-secret")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False
    TESTING = False
    DEBUG = False

    # FR-20: Optional SMTP email delivery (disabled by default; CI/Docker-safe)
    MAIL_ENABLED = os.getenv("MAIL_ENABLED", "false").lower() == "true"
    MAIL_HOST = os.getenv("MAIL_HOST", "")
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_FROM = os.getenv("MAIL_FROM", "noreply@clinicportal.local")
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "true").lower() == "true"


class DevelopmentConfig(Config):
    DEBUG = True


class TestingConfig(Config):
    TESTING = True
    MAIL_ENABLED = False


class ProductionConfig(Config):
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "true").lower() == "true"


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}