import importlib
import os
import pkgutil

from flask import Flask, jsonify, request, session

from config import get_config
from models.db import DatabaseManager
from utils.csrf import check_csrf, get_token
from utils.translation import t


def create_app(config_name="development", config_overrides=None):
    app = Flask(__name__)

    config_cls = get_config(config_name)
    app.config.from_object(config_cls)
    if config_overrides:
        app.config.update(config_overrides)

    init_extensions(app)
    register_hooks(app)
    register_error_handlers(app)
    register_blueprints(app)
    import models.cancellation_subscribers

    return app


def init_extensions(app):
    db_manager = DatabaseManager.get_instance()
    db_manager.init_app(app)


def register_hooks(app):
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


def register_error_handlers(app):
    @app.errorhandler(404)
    def not_found(error):
        if request.accept_mimetypes.best == "application/json":
            return jsonify({"error": "Not found"}), 404
        return "Page not found", 404

    @app.errorhandler(500)
    def internal_error(error):
        if request.accept_mimetypes.best == "application/json":
            return jsonify({"error": "Internal server error"}), 500
        return "Internal server error", 500


def register_blueprints(app):
    folder = os.path.join(os.path.dirname(__file__), "controllers")
    for module_info in pkgutil.iter_modules([folder]):
        module = importlib.import_module("controllers." + module_info.name)
        app.register_blueprint(module.bp)


if __name__ == "__main__":
    create_app("development").run(use_reloader=False)