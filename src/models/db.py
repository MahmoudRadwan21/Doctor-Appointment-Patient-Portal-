import os

import pyodbc
from dotenv import load_dotenv

load_dotenv()


def get_connection():
    return pyodbc.connect(os.getenv("DB_CONNECTION"))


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