"""Observer / EventBus adapter stub backed by in-process subscribers and Celery dispatch."""

from __future__ import annotations

from collections.abc import Sequence

from src.domain.interfaces.event_bus import DomainEvent, DomainEventSubscriber, EventBus


class CeleryEventBus(EventBus):
    """Dispatches domain events to injected synchronous observers and Celery task queues."""

    def __init__(self, *, subscribers: Sequence[DomainEventSubscriber] = ()) -> None:
        self._subscribers: tuple[DomainEventSubscriber, ...] = tuple(subscribers)

    def publish(self, event: DomainEvent) -> None:
        raise NotImplementedError(f"CeleryEventBus.publish stub ({event.event_id}).")
