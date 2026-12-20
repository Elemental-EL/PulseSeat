"""Abstract repository ports for domain aggregates."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from uuid import UUID

from src.domain.entities.event import Event
from src.domain.entities.order import Order
from src.domain.entities.reservation import Reservation
from src.domain.entities.seat import Seat


class EventRepository(ABC):
    """Persistence port for Event aggregates."""

    @abstractmethod
    def get_by_id(self, event_id: UUID) -> Event | None:
        """Fetch an event aggregate by primary identifier."""

    @abstractmethod
    def save(self, event: Event) -> None:
        """Persist changes to an event aggregate."""


class SeatRepository(ABC):
    """Persistence port for Seat entities."""

    @abstractmethod
    def get_by_id(self, event_id: UUID, seat_id: UUID) -> Seat | None:
        """Fetch a seat scoped by partition key `event_id` and `seat_id`."""

    @abstractmethod
    def list_by_event(self, event_id: UUID) -> Sequence[Seat]:
        """List all seats belonging to an event."""

    @abstractmethod
    def save(self, seat: Seat) -> None:
        """Persist seat state and optimistic version transition."""


class ReservationRepository(ABC):
    """Persistence port for temporary Reservation holds."""

    @abstractmethod
    def get_by_id(self, reservation_id: UUID) -> Reservation | None:
        """Fetch a reservation hold by identifier."""

    @abstractmethod
    def save(self, reservation: Reservation) -> None:
        """Persist a temporary reservation hold."""


class OrderRepository(ABC):
    """Persistence port for finalized Order records."""

    @abstractmethod
    def get_by_id(self, order_id: UUID) -> Order | None:
        """Fetch an order by identifier."""

    @abstractmethod
    def save(self, order: Order) -> None:
        """Persist a confirmed order."""
