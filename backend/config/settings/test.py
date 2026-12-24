"""Deterministic in-memory Django settings for unit and integration test execution."""

from __future__ import annotations

from src.infrastructure.logging.config import build_logging_config

from .base import *

DEBUG = False
SECRET_KEY = "pulseseat-deterministic-test-secret-key-not-for-prod"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "pulseseat-test-cache",
    }
}

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
USE_IN_MEMORY_LOCKS = True

LOGGING = build_logging_config(debug=False)
