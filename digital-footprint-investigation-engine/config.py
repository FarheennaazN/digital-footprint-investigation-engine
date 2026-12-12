import os
import secrets

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE_DIR = os.path.join(BASE_DIR, "database")
DATABASE_PATH = os.environ.get("DFIE_DATABASE_PATH", os.path.join(DATABASE_DIR, "dfie.db"))


class Config:
    """Application configuration for Digital Footprint Investigation Engine."""

    APP_NAME = "Digital Footprint Investigation Engine"
    SECRET_KEY = os.environ.get("DFIE_SECRET_KEY") or secrets.token_hex(32)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("DFIE_HTTPS_ONLY", "false").lower() == "true"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 8
    DATABASE_PATH = DATABASE_PATH
    REQUEST_TIMEOUT = 10
    MAX_REDIRECTS = 4
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024  # 2 MB max request body
    USER_AGENT = "DigitalFootprintInvestigationEngine/1.0 (+Public-OSINT-Research)"
