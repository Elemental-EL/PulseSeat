"""GoF Observer / Domain EventBus port."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class DomainEvent:
    """Base immutable domain event record."""

    event_id: UUID
    occurred_at: datetime


class DomainEventSubscriber(ABC):
    """Observer contract reacting to published domain events."""

    @abstractmethod
    def handle(self, event: DomainEvent) -> None:
        """Process a domain event emission."""


class EventBus(ABC):
    """Abstract publisher port decoupling domain/use-cases from async brokers."""

    @abstractmethod
    def publish(self, event: DomainEvent) -> None:
        """Publish a domain event to registered subscribers / async workers."""
