"""
Configuration settings for EVENTMATE.
Ramanujan Integer Partition-Based College Event Management System.
"""

import os
from datetime import timedelta

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get("EVENTMATE_SECRET_KEY", "eventmate-ramanujan-1729-partition-secret-key")
    DATABASE_PATH = os.environ.get(
        "EVENTMATE_DB_PATH",
        os.path.join(BASE_DIR, "database", "eventmate.db"),
    )
    REPORTS_DIR = os.path.join(BASE_DIR, "reports")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    MAX_PARTITION_ENUMERATION_DISPLAY = 250
    MAX_ENUMERATE_N = 60
    WTF_CSRF_ENABLED = True


class TestConfig(Config):
    TESTING = True
    DATABASE_PATH = ":memory:"
    WTF_CSRF_ENABLED = False
