from datetime import timedelta
import os

from dotenv import load_dotenv

load_dotenv()


class Config:
    ENV_NAME = "base"
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=int(os.getenv("SESSION_IDLE_MINUTES", "30")))
    MAX_CONTENT_LENGTH = 1024 * 1024
    PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-secret")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False
    TESTING = False
    DEBUG = False
    CSRF_ENABLED = True

    DB_CONNECTION = os.getenv("DB_CONNECTION", "")

    MAIL_ENABLED = os.getenv("MAIL_ENABLED", "false").lower() == "true"
    MAIL_HOST = os.getenv("MAIL_HOST", "")
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_FROM = os.getenv("MAIL_FROM", "noreply@clinicportal.local")
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "true").lower() == "true"


class DevelopmentConfig(Config):
    ENV_NAME = "development"
    DEBUG = True
    DB_CONNECTION = os.getenv("DEV_DB_CONNECTION") or os.getenv("DB_CONNECTION", "")


class TestingConfig(Config):
    ENV_NAME = "testing"
    TESTING = True
    DEBUG = False
    MAIL_ENABLED = False
    SECRET_KEY = "test-secret-key"
    DB_CONNECTION = os.getenv("TEST_DB_CONNECTION") or os.getenv("DB_CONNECTION", "")


class ProductionConfig(Config):
    ENV_NAME = "production"
    DEBUG = False
    TESTING = False
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "true").lower() == "true"
    DB_CONNECTION = os.getenv("PROD_DB_CONNECTION") or os.getenv("DB_CONNECTION", "")


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config(config_name="development"):
    if config_name not in config_by_name:
        valid = ", ".join(sorted(config_by_name.keys()))
        raise ValueError(f"Unknown config_name '{config_name}'. Valid options: {valid}")
    return config_by_name[config_name]