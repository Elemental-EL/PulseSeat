"""Local development Django settings."""

from __future__ import annotations

import os

from src.infrastructure.logging.config import build_logging_config

from .base import *

DEBUG = os.environ.get("DJANGO_DEBUG", "true").lower() in {"1", "true", "yes"}

if os.environ.get("USE_SQLITE_LOCAL", "false").lower() in {"1", "true", "yes"}:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

LOGGING = build_logging_config(debug=DEBUG)
