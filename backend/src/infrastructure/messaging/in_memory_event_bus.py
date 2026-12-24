"""In-memory Observer EventBus implementation with per-handler exception isolation."""

from __future__ import annotations

from collections import defaultdict

import structlog

from src.domain.events import DomainEvent
from src.domain.interfaces.event_bus import EventBus, EventHandler

logger = structlog.get_logger(__name__)


class InMemoryEventBus(EventBus):
    """Dispatches domain events to registered observers without letting observer errors abort."""

    def __init__(self) -> None:
        self._subscribers: dict[type[DomainEvent], list[EventHandler]] = defaultdict(list)

    def subscribe(self, event_type: type[DomainEvent], handler: EventHandler) -> None:
        self._subscribers[event_type].append(handler)

    def publish(self, event: DomainEvent) -> None:
        for registered_type, handlers in list(self._subscribers.items()):
            if not isinstance(event, registered_type):
                continue
            for handler in list(handlers):
                try:
                    handler.handle(event)
                except Exception:
                    logger.exception(
                        "domain_event_observer_failed",
                        event_type=type(event).__name__,
                        handler=type(handler).__name__,
                    )
