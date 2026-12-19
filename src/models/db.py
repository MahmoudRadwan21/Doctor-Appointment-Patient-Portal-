import os
import threading

import pyodbc
from dotenv import load_dotenv
from flask import current_app, has_app_context

load_dotenv()


class DatabaseManager:
    """Thread-safe Singleton managing database connection configuration and access."""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    instance = super().__new__(cls)
                    instance._connection_string = None
                    instance._configured = False
                    cls._instance = instance
        return cls._instance

    @classmethod
    def get_instance(cls):
        return cls()

    @classmethod
    def reset_instance(cls):
        """Reset singleton state (intended for isolated unit tests)."""
        with cls._lock:
            cls._instance = None

    def configure(self, connection_string):
        with self._lock:
            self._connection_string = connection_string or ""
            self._configured = True

    def init_app(self, app):
        self.configure(app.config.get("DB_CONNECTION", ""))
        app.extensions["db_manager"] = self

    @property
    def connection_string(self):
        if has_app_context() and "DB_CONNECTION" in current_app.config:
            return current_app.config["DB_CONNECTION"] or ""
        if self._configured:
            return self._connection_string
        return os.getenv("DB_CONNECTION", "")

    def get_connection(self):
        conn_str = self.connection_string
        if not conn_str:
            raise RuntimeError(
                "Database connection string is not configured. "
                "Set DB_CONNECTION or initialize the app with create_app()."
            )
        return pyodbc.connect(conn_str)

    def query(self, sql, params=()):
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(sql, params)
            return cursor.fetchall()
        finally:
            conn.close()

    def execute(self, sql, params=()):
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(sql, params)
            conn.commit()
        finally:
            conn.close()


def get_connection():
    return DatabaseManager.get_instance().get_connection()


def query(sql, params=()):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(sql, params)
        return cursor.fetchall()
    finally:
        conn.close()


def execute(sql, params=()):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(sql, params)
        conn.commit()
    finally:
        conn.close()