import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{BASE_DIR / 'instance' / 'laundry.db'}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    PESAPAL_CONSUMER_KEY = os.getenv("PESAPAL_CONSUMER_KEY", "")
    PESAPAL_CONSUMER_SECRET = os.getenv("PESAPAL_CONSUMER_SECRET", "")
    PESAPAL_ENV = os.getenv("PESAPAL_ENV", "sandbox")  # "sandbox" or "live"
    PESAPAL_CURRENCY = os.getenv("PESAPAL_CURRENCY", "USD")

    ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")

    UPLOAD_FOLDER = BASE_DIR / "app" / "static" / "images" / "uploads"
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024
