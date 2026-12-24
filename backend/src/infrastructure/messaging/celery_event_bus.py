"""Observer / EventBus adapter stub reserved for Sprint 2 Celery asynchronous dispatch."""

from __future__ import annotations

from collections import defaultdict

from src.domain.events import DomainEvent
from src.domain.interfaces.event_bus import EventBus, EventHandler


class CeleryEventBus(EventBus):
    """Sprint 2 placeholder for asynchronous Celery domain event dispatch."""

    def __init__(self) -> None:
        self._subscribers: dict[type[DomainEvent], list[EventHandler]] = defaultdict(list)

    def subscribe(self, event_type: type[DomainEvent], handler: EventHandler) -> None:
        self._subscribers[event_type].append(handler)

    def publish(self, event: DomainEvent) -> None:
        raise NotImplementedError(f"CeleryEventBus.publish stub ({type(event).__name__}).")
