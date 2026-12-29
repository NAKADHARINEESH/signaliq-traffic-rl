"""Application configuration profiles for the Traffic Signal RL platform."""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"


class BaseConfig:
    """Shared base configuration across all runtime environments."""

    APP_NAME = "SignalIQ"
    PROJECT_TITLE = "Reinforcement Learning-Based Adaptive Traffic Signal Optimization"
    APP_VERSION = "6.0.0-final"
    CURRENT_PHASE = 6
    TOTAL_PHASES = 6

    SECRET_KEY = os.environ.get("SECRET_KEY", "signaliq-dev-secret-change-in-production")
    DATABASE_PATH = Path(
        os.environ.get("DATABASE_PATH", str(DATA_DIR / "traffic_rl.db"))
    )
    if not DATABASE_PATH.is_absolute():
        DATABASE_PATH = BASE_DIR / DATABASE_PATH

    # Secure session cookie configuration
    SESSION_COOKIE_NAME = "signaliq_session"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)

    # CSRF & local auth settings
    CSRF_ENABLED = True
    ALLOW_LOCAL_RESET_LINK = False
    RESET_TOKEN_TTL_MINUTES = 15

    JSON_SORT_KEYS = False
    DEBUG = False
    TESTING = False


class DevelopmentConfig(BaseConfig):
    """Local development configuration."""

    ENV_NAME = "development"
    DEBUG = True
    ALLOW_LOCAL_RESET_LINK = True


class TestingConfig(BaseConfig):
    """Isolated testing configuration using an explicit or temporary SQLite DB."""

    ENV_NAME = "testing"
    TESTING = True
    DEBUG = False
    ALLOW_LOCAL_RESET_LINK = True
    DATABASE_PATH = DATA_DIR / "test_traffic_rl.db"


class ProductionConfig(BaseConfig):
    """Production configuration with strict defaults."""

    ENV_NAME = "production"
    DEBUG = False
    SESSION_COOKIE_SECURE = True
    ALLOW_LOCAL_RESET_LINK = False


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config(config_name: str | None = None) -> type[BaseConfig]:
    """Resolve configuration class from argument or FLASK_ENV variable."""
    env = (config_name or os.environ.get("FLASK_ENV", "development")).strip().lower()
    return CONFIG_MAP.get(env, DevelopmentConfig)
