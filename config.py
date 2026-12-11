import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE_DIR = os.path.join(BASE_DIR, "database")
DATABASE_PATH = os.path.join(DATABASE_DIR, "dfie.db")


class Config:
    """Application configuration for Digital Footprint Investigation Engine."""

    APP_NAME = "Digital Footprint Investigation Engine"
    SECRET_KEY = os.environ.get("DFIE_SECRET_KEY", "dfie-dev-local-session-key-change-in-prod")
    DATABASE_PATH = DATABASE_PATH
    REQUEST_TIMEOUT = 10
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024  # 2 MB max request body
    USER_AGENT = "DigitalFootprintInvestigationEngine/1.0 (+Public-OSINT-Research)"
