"""Shared base settings for PulseSeat Django 5.1 backend."""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path
from typing import Any

from src.infrastructure.logging.config import build_logging_config

BASE_DIR: Path = Path(__file__).resolve().parents[2]
REPO_ROOT: Path = BASE_DIR.parent


def _split_csv_env(name: str, default: str) -> list[str]:
    raw_value = os.environ.get(name, default)
    return [item.strip() for item in raw_value.split(",") if item.strip()]


SECRET_KEY: str = os.environ.get(
    "DJANGO_SECRET_KEY",
    "insecure-dev-placeholder-override-via-env",
)
DEBUG: bool = os.environ.get("DJANGO_DEBUG", "false").lower() in {"1", "true", "yes"}

ALLOWED_HOSTS: list[str] = _split_csv_env(
    "DJANGO_ALLOWED_HOSTS",
    "localhost,127.0.0.1,backend-1,backend-2,nginx",
)

INSTALLED_APPS: list[str] = [
    "django_prometheus",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt",
    "drf_spectacular",
    "src.infrastructure.persistence",
]

AUTH_USER_MODEL = "persistence.User"

MIDDLEWARE: list[str] = [
    "django_prometheus.middleware.PrometheusBeforeMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "src.presentation.middleware.RequestContextAndSecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_prometheus.middleware.PrometheusAfterMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES: list[dict[str, Any]] = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

DATABASES: dict[str, dict[str, Any]] = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "pulseseat"),
        "USER": os.environ.get("POSTGRES_USER", "pulseseat_app"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "pulseseat_local_dev_password"),
        "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": 60,
    }
}

REDIS_URL: str = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

CACHES: dict[str, dict[str, Any]] = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
    }
}

AUTH_PASSWORD_VALIDATORS: list[dict[str, str]] = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT: Path = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

CORS_ALLOWED_ORIGINS: list[str] = _split_csv_env(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost,http://localhost:3000,http://127.0.0.1",
)

REST_FRAMEWORK: dict[str, Any] = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "EXCEPTION_HANDLER": "src.presentation.api.v1.exceptions.custom_exception_handler",
}

SIMPLE_JWT: dict[str, Any] = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": False,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

SEAT_HOLD_TTL_SECONDS: int = int(os.environ.get("SEAT_HOLD_TTL_SECONDS", "600"))
SEAT_LOCK_TTL_SECONDS: int = int(os.environ.get("SEAT_LOCK_TTL_SECONDS", "10"))
MAX_ACTIVE_HOLDS_PER_EVENT: int = int(os.environ.get("MAX_ACTIVE_HOLDS_PER_EVENT", "4"))
SEAT_MAP_CACHE_TTL_SECONDS: int = int(os.environ.get("SEAT_MAP_CACHE_TTL_SECONDS", "30"))
USE_IN_MEMORY_LOCKS: bool = os.environ.get("USE_IN_MEMORY_LOCKS", "false").lower() in {
    "1",
    "true",
    "yes",
}

SPECTACULAR_SETTINGS: dict[str, Any] = {
    "OAS_VERSION": "3.1.0",
    "TITLE": "PulseSeat API",
    "DESCRIPTION": (
        "High-concurrency flash-sale event ticketing and seat reservation REST contract."
    ),
    "VERSION": "0.2.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_NAME_OVERRIDES": {
        "EventStatusEnum": "src.domain.entities.event.EventStatus",
        "SeatStatusEnum": "src.domain.states.seat_state.SeatStatus",
        "ReservationStatusEnum": "src.domain.entities.reservation.ReservationStatus",
        "OrderStatusEnum": "src.domain.entities.order.OrderStatus",
        "PaymentProviderEnum": [
            ("modern_card", "modern_card"),
            ("wallet", "wallet"),
            ("legacy_bank", "legacy_bank"),
        ],
    },
}

CELERY_BROKER_URL: str = os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/1")
CELERY_RESULT_BACKEND: str = os.environ.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/2")
CELERY_ACCEPT_CONTENT: list[str] = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = "UTC"
CELERY_IMPORTS: tuple[str, ...] = ("src.infrastructure.messaging.tasks",)
CELERY_BEAT_SCHEDULE: dict[str, dict[str, Any]] = {
    "expire-stale-reservations-every-minute": {
        "task": "src.infrastructure.messaging.tasks.expire_stale_reservations_task",
        "schedule": 60.0,
    },
}

PAYMENT_GATEWAY_PROVIDER: str = os.environ.get("PAYMENT_GATEWAY_PROVIDER", "modern_stripe")

LOGGING: dict[str, Any] = build_logging_config(debug=DEBUG)
