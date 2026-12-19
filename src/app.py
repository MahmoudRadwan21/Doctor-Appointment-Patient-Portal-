import importlib
import os
import pkgutil

from flask import Flask, redirect, request, session, url_for

from config import config_by_name
from utils.csrf import check_csrf, get_token
from utils.translation import t


_INSECURE_SECRET_KEYS = ('', 'dev-only-secret', 'change-me', 'change-me-to-a-long-random-string', 'change-me')


def _is_production(name):
    import os as _os
    value = name if name is not None else (_os.getenv("APP_ENV") or _os.getenv("FLASK_ENV") or "")
    return "production" in str(value).lower()


def _validate_production_config(app):
    """Fail fast instead of silently running production with a default secret."""
    key = app.config.get("SECRET_KEY") or ""
    if key in _INSECURE_SECRET_KEYS:
        raise RuntimeError("SECRET_KEY is missing or a default value; set a strong SECRET_KEY in the environment.")
    mail_on = str(app.config.get("MAIL_ENABLED", "")).strip().lower() in ("1", "true", "yes", "on")
    if mail_on and not app.config.get("PUBLIC_BASE_URL"):
        raise RuntimeError("PUBLIC_BASE_URL must be set in production when MAIL_ENABLED is true.")


def create_app(config_name="development"):
    app = Flask(__name__)
    app.config.from_object(config_by_name[config_name])

    app.before_request(check_csrf)

    @app.before_request
    def enforce_password_change():
        if "user_id" not in session or not session.get("must_change_password"):
            return None
        allowed = {"auth.change_password", "auth.logout", "language.switch", "static"}
        if request.endpoint in allowed:
            return None
        return redirect(url_for("auth.change_password"))

    @app.after_request
    def set_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if request.endpoint == "auth.reset_password":
            response.headers["Referrer-Policy"] = "no-referrer"
            response.headers["Cache-Control"] = "no-store"
        from flask import request as _rq, session as _ss
        if _ss.get("user_id") and _rq.endpoint != "static" and "Cache-Control" not in response.headers:
            response.headers["Cache-Control"] = "no-store"
        return response

    app.jinja_env.globals["csrf_token"] = get_token
    app.jinja_env.globals["t"] = t

    @app.context_processor
    def inject_language():
        unread = 0
        user_id = session.get("user_id")
        if user_id:
            try:
                from models.notification import Notification
                unread = Notification.count_unread(user_id)
            except Exception:
                unread = 0
        return {
            "lang": session.get("lang", "en"),
            "unread_notifications": unread,
        }

    register_blueprints(app)
    import models.cancellation_subscribers  # registers FR-9 Observer subscribers
    if _is_production(config_name):
        _validate_production_config(app)
    return app


def register_blueprints(app):
    folder = os.path.join(os.path.dirname(__file__), "controllers")
    for module_info in pkgutil.iter_modules([folder]):
        module = importlib.import_module("controllers." + module_info.name)
        app.register_blueprint(module.bp)


if __name__ == "__main__":
    env = os.getenv("FLASK_ENV", "development")
    host = os.getenv("FLASK_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_PORT", "5000"))
    create_app(env).run(host=host, port=port, use_reloader=False)