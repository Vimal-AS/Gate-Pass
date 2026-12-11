import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _env_bool(key: str, default: bool = False) -> bool:
    val = os.getenv(key)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    """Base application configuration."""

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-insecure-fallback-change-in-env")
    QR_SIGNING_SALT = os.getenv("QR_SIGNING_SALT", "smartgate-qr-token-salt-v1")

    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(BASE_DIR / 'instance' / 'smartgate.db').as_posix()}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Session & Cookie Hardening
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", False)
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    # CSRF Protection
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600

    # Rate Limiting
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_HEADERS_ENABLED = True

    # Application Paths & Limits
    QR_OUTPUT_DIR = str(BASE_DIR / "app" / "static" / "qr")
    APP_BASE_URL = os.getenv("APP_BASE_URL", "http://127.0.0.1:5000")
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024  # 2 MB request ceiling

    # Authentication Provider ('auto' uses Supabase when SUPABASE_URL & SUPABASE_ANON_KEY are set)
    AUTH_PROVIDER = os.getenv("AUTH_PROVIDER", "auto")
    SUPABASE_URL = os.getenv("SUPABASE_URL", "")
    SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "")
    SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")

    # Seed defaults
    ADMIN_NAME = os.getenv("ADMIN_NAME", "Chief Warden")
    ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@smartgate.edu")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "Admin@SmartGate2026")
    DEMO_STUDENT_EMAIL = os.getenv("DEMO_STUDENT_EMAIL", "student@smartgate.edu")
    DEMO_STUDENT_PASSWORD = os.getenv("DEMO_STUDENT_PASSWORD", "Student@2026")


class DevelopmentConfig(Config):
    DEBUG = True


class TestingConfig(Config):
    TESTING = True
    WTF_CSRF_ENABLED = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    RATELIMIT_ENABLED = False
    SERVER_NAME = "localhost"
    SUPABASE_URL = ""
    SUPABASE_ANON_KEY = ""
    SUPABASE_SERVICE_ROLE_KEY = ""


class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", False)


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
