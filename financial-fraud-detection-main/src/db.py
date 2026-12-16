"""Database connection helpers. Credentials come from .env and are never printed.

.env keys: DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD
"""
import os
from pathlib import Path

import pymysql
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def _settings():
    host = os.getenv("DB_HOST", "127.0.0.1")
    return {
        "host": "127.0.0.1" if host == "localhost" else host,  # avoid IPv6 'localhost' surprises
        "port": int(os.getenv("DB_PORT", "3307")),
        "user": os.getenv("DB_USER", "root"),
        "password": os.environ["DB_PASSWORD"],  # KeyError if missing; value is never shown
        "database": os.getenv("DB_NAME", "fraud_detection"),
    }


def get_db_engine():
    """SQLAlchemy engine: mysql+pymysql://<user>:***@<host>:<port>/<database>."""
    s = _settings()
    url = URL.create("mysql+pymysql", username=s["user"], password=s["password"],
                     host=s["host"], port=s["port"], database=s["database"])
    return create_engine(url, pool_pre_ping=True)


def get_db_connection():
    """Raw PyMySQL connection for lightweight queries."""
    return pymysql.connect(**_settings(), connect_timeout=10)
