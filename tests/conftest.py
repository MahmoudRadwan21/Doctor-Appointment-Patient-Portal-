import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from app import create_app
from models.db import DatabaseManager


@pytest.fixture
def app():
    application = create_app("testing", {"CSRF_ENABLED": False})
    yield application
    DatabaseManager.reset_instance()


@pytest.fixture
def client(app):
    return app.test_client()