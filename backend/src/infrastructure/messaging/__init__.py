"""GoF Observer / EventBus and Celery asynchronous messaging adapters."""

from __future__ import annotations

from src.infrastructure.messaging.celery_event_bus import CeleryEventBus

__all__ = ["CeleryEventBus"]
