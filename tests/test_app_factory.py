import threading

import pytest

from app import create_app
from config import DevelopmentConfig, ProductionConfig, TestingConfig, get_config
from models.db import DatabaseManager


@pytest.fixture(autouse=True)
def reset_db_singleton():
    yield
    DatabaseManager.reset_instance()


def test_get_config_returns_expected_classes():
    assert get_config("development") is DevelopmentConfig
    assert get_config("testing") is TestingConfig
    assert get_config("production") is ProductionConfig


def test_create_app_invalid_config_raises():
    with pytest.raises(ValueError):
        create_app("staging")


def test_create_app_testing_config():
    app = create_app("testing")
    assert app.config["ENV_NAME"] == "testing"
    assert app.config["TESTING"] is True
    assert app.config["DEBUG"] is False
    assert app.config["MAIL_ENABLED"] is False
    assert app.config["CSRF_ENABLED"] is True
    assert app.config["SECRET_KEY"] == "test-secret-key"


def test_create_app_production_config():
    app = create_app("production")
    assert app.config["ENV_NAME"] == "production"
    assert app.config["DEBUG"] is False
    assert app.config["TESTING"] is False
    assert app.config["SESSION_COOKIE_SECURE"] is True


def test_create_app_config_overrides():
    app = create_app("testing", {"CSRF_ENABLED": False, "CUSTOM_FLAG": "on"})
    assert app.config["CSRF_ENABLED"] is False
    assert app.config["CUSTOM_FLAG"] == "on"


def test_database_manager_is_singleton():
    first = DatabaseManager()
    second = DatabaseManager.get_instance()
    assert first is second


def test_database_manager_registered_in_extensions(app):
    assert app.extensions["db_manager"] is DatabaseManager.get_instance()


def test_database_manager_thread_safe_singleton():
    DatabaseManager.reset_instance()
    instances = []
    barrier = threading.Barrier(8)

    def worker():
        barrier.wait()
        instances.append(DatabaseManager.get_instance())

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(instances) == 8
    assert len({id(obj) for obj in instances}) == 1


def test_database_manager_uses_active_app_context():
    dev_app = create_app("development", {"DB_CONNECTION": "DRIVER=DevFake;"})
    test_app = create_app("testing", {"DB_CONNECTION": "DRIVER=TestFake;"})
    manager = DatabaseManager.get_instance()

    with dev_app.app_context():
        assert manager.connection_string == "DRIVER=DevFake;"

    with test_app.app_context():
        assert manager.connection_string == "DRIVER=TestFake;"


def test_database_manager_missing_connection_raises():
    app = create_app("testing", {"DB_CONNECTION": ""})
    with app.app_context():
        with pytest.raises(RuntimeError):
            DatabaseManager.get_instance().get_connection()


def test_csrf_enabled_by_default():
    app = create_app("testing")
    client = app.test_client()
    response = client.post("/__csrf_probe__")
    assert response.status_code == 400


def test_csrf_can_be_disabled_via_config(client):
    response = client.post("/__csrf_probe__")
    assert response.status_code == 404


def test_404_handler_returns_json_when_requested(client):
    response = client.get("/__missing__", headers={"Accept": "application/json"})
    assert response.status_code == 404
    assert response.get_json() == {"error": "Not found"}


def test_404_handler_returns_text_for_html(client):
    response = client.get("/__missing__", headers={"Accept": "text/html"})
    assert response.status_code == 404
    assert b"Page not found" in response.data