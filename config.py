import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY")
    if not SECRET_KEY:
        raise RuntimeError("SECRET_KEY environment variable must be set.")
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{BASE_DIR / 'instance' / 'laundry.db'}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    PESAPAL_CONSUMER_KEY = os.getenv("PESAPAL_CONSUMER_KEY", "")
    PESAPAL_CONSUMER_SECRET = os.getenv("PESAPAL_CONSUMER_SECRET", "")
    if not PESAPAL_CONSUMER_KEY or not PESAPAL_CONSUMER_SECRET:
        raise RuntimeError("PESAPAL_CONSUMER_KEY and PESAPAL_CONSUMER_SECRET environment variables must be set.")
    PESAPAL_ENV = os.getenv("PESAPAL_ENV", "sandbox")  # "sandbox" or "live"
    PESAPAL_CURRENCY = os.getenv("PESAPAL_CURRENCY", "USD")
    PESAPAL_COUNTRY_CODE = os.getenv("PESAPAL_COUNTRY_CODE", "KE")

    ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
    if not ADMIN_USERNAME or not ADMIN_PASSWORD:
        raise RuntimeError("ADMIN_USERNAME and ADMIN_PASSWORD environment variables must be set.")

    UPLOAD_FOLDER = BASE_DIR / "app" / "static" / "images" / "uploads"
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024
