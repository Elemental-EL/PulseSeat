"""Django ORM persistence models (scaffold abstract base only)."""

from __future__ import annotations

from django.db import models


class TimeStampedModel(models.Model):
    """Abstract base ORM model providing audit timestamps for concrete persistence tables."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
