"""GoF Observer / Domain EventBus ports."""

from __future__ import annotations

from abc import ABC, abstractmethod

from src.domain.events import DomainEvent


class EventHandler(ABC):
    """Observer contract reacting to published domain events."""

    @abstractmethod
    def handle(self, event: DomainEvent) -> None:
        """Process a domain event emission."""


class EventBus(ABC):
    """Publisher port decoupling use cases from concrete observers/brokers."""

    @abstractmethod
    def subscribe(self, event_type: type[DomainEvent], handler: EventHandler) -> None:
        """Register an observer handler for a domain event class."""

    @abstractmethod
    def publish(self, event: DomainEvent) -> None:
        """Publish a domain event to all subscribed handlers matching its type."""
