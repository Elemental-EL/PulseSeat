"""Django AppConfig registering the persistence infrastructure package."""

from __future__ import annotations

from django.apps import AppConfig


class PersistenceConfig(AppConfig):
    """Django application metadata for ORM models and migrations."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "src.infrastructure.persistence"
    label = "persistence"
    verbose_name = "PulseSeat Persistence Infrastructure"
