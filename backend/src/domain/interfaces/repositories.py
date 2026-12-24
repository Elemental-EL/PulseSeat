"""ISP-compliant abstract repository ports for domain aggregates."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID

from src.domain.entities.event import Event
from src.domain.entities.order import Order
from src.domain.entities.reservation import Reservation
from src.domain.entities.seat import Seat


@dataclass(frozen=True, slots=True)
class SeatAvailabilityCounts:
    """Aggregated seat capacity and availability counts for an event."""

    total_seats: int
    available_seats: int


class EventRepository(ABC):
    """Persistence port for Event aggregates."""

    @abstractmethod
    def get_by_id(self, event_id: UUID) -> Event | None:
        """Fetch an event aggregate by primary identifier."""

    @abstractmethod
    def list_published(self) -> Sequence[Event]:
        """List all published events ordered deterministically."""

    @abstractmethod
    def save(self, event: Event) -> None:
        """Persist a new or updated event aggregate."""


class SeatRepository(ABC):
    """Persistence port for Seat entities with optimistic concurrency control."""

    @abstractmethod
    def get_by_id(self, seat_id: UUID) -> Seat | None:
        """Fetch a seat entity by primary identifier."""

    @abstractmethod
    def list_by_event(self, event_id: UUID) -> Sequence[Seat]:
        """List all seats belonging to an event."""

    @abstractmethod
    def count_availability_by_events(
        self, event_ids: Sequence[UUID]
    ) -> Mapping[UUID, SeatAvailabilityCounts]:
        """Batch-compute total and available seat counts keyed by event ID."""

    @abstractmethod
    def bulk_create(self, seats: Sequence[Seat]) -> None:
        """Insert a batch of newly created seat entities atomically."""

    @abstractmethod
    def save(self, seat: Seat) -> None:
        """Persist seat state transition with optimistic version check."""


class ReservationRepository(ABC):
    """Persistence port for temporary Reservation holds."""

    @abstractmethod
    def get_by_id(self, reservation_id: UUID) -> Reservation | None:
        """Fetch a reservation hold by identifier."""

    @abstractmethod
    def list_by_user(self, user_id: int) -> Sequence[Reservation]:
        """List all reservations owned by a user."""

    @abstractmethod
    def get_active_for_seat(self, seat_id: UUID) -> Reservation | None:
        """Return the currently active reservation for a seat, if any."""

    @abstractmethod
    def save(self, reservation: Reservation) -> None:
        """Persist a new or updated reservation hold."""


class OrderRepository(ABC):
    """Persistence port for finalized Order records (Sprint 2 stub)."""

    @abstractmethod
    def get_by_id(self, order_id: UUID) -> Order | None:
        """Fetch an order by identifier."""

    @abstractmethod
    def save(self, order: Order) -> None:
        """Persist a confirmed order."""
