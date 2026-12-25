"""ISP-compliant abstract repository, idempotency, and audit ports."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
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


@dataclass(frozen=True, slots=True)
class IdempotencyRecord:
    """Persisted idempotency record mapping (user_id, key) to payload hash and order ID."""

    key: str
    user_id: int
    request_fingerprint: str
    order_id: UUID
    created_at: datetime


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
    def count_active_by_user_for_event(self, user_id: int, event_id: UUID, now: datetime) -> int:
        """Count non-expired ACTIVE reservations held by a user for a given event."""

    @abstractmethod
    def list_expired_active(self, now: datetime, limit: int = 100) -> list[Reservation]:
        """List overdue ACTIVE reservations eligible for background reclamation."""

    @abstractmethod
    def save(self, reservation: Reservation) -> None:
        """Persist a new or updated reservation hold."""


class OrderRepository(ABC):
    """Persistence port for ticket purchase Orders."""

    @abstractmethod
    def get_by_id(self, order_id: UUID) -> Order | None:
        """Fetch an order by primary identifier."""

    @abstractmethod
    def get_by_idempotency_key(self, idempotency_key: str, user_id: int) -> Order | None:
        """Fetch an order previously created under (user_id, idempotency_key)."""

    @abstractmethod
    def list_by_user(self, user_id: int) -> Sequence[Order]:
        """List all orders belonging to a user ordered newest first."""

    @abstractmethod
    def list_by_event(self, event_id: UUID) -> Sequence[Order]:
        """List all orders associated with an event."""

    @abstractmethod
    def save(self, order: Order) -> None:
        """Persist a new or updated order record."""


class IdempotencyStore(ABC):
    """Persistence port for request idempotency records."""

    @abstractmethod
    def get(self, key: str, user_id: int) -> IdempotencyRecord | None:
        """Lookup an existing idempotency record scoped to (user_id, key)."""

    @abstractmethod
    def save(self, record: IdempotencyRecord) -> None:
        """Persist a new idempotency record."""


class AuditWriter(ABC):
    """Append-only port for durable audit trail persistence."""

    @abstractmethod
    def record(
        self,
        event_type: str,
        actor_id: int | None,
        aggregate_id: str,
        payload: dict[str, object],
        created_at: datetime,
    ) -> None:
        """Write an immutable structured audit event entry."""
