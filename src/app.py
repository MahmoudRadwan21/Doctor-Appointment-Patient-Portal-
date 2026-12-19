import importlib
import os
import pkgutil

from flask import Flask, redirect, request, session, url_for

from config import config_by_name
from utils.csrf import check_csrf, get_token
from utils.translation import t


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