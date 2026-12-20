"""Hardened production Django settings."""

from __future__ import annotations

import os

from django.core.exceptions import ImproperlyConfigured

from src.infrastructure.logging.config import build_logging_config

from .base import *

DEBUG = False

_raw_secret = os.environ.get("DJANGO_SECRET_KEY", "")
if not _raw_secret or _raw_secret == "insecure-dev-placeholder-override-via-env":
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY environment variable must be explicitly configured in production."
    )
SECRET_KEY = _raw_secret

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True

LOGGING = build_logging_config(debug=False)
