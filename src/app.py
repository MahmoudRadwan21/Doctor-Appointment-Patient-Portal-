import importlib
import os
import pkgutil

from flask import Flask, session

from config import config_by_name
from utils.csrf import check_csrf, get_token
from utils.translation import t


def create_app(config_name="development"):
    app = Flask(__name__)
    app.config.from_object(config_by_name[config_name])

    app.before_request(check_csrf)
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
    create_app("development").run(use_reloader=False)