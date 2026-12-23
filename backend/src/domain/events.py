"""Immutable domain events emitted by PulseSeat use cases (pure Python)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class DomainEvent:
    """Base immutable domain event record."""

    occurred_at: datetime


@dataclass(frozen=True, slots=True)
class EventCreatedEvent(DomainEvent):
    """Emitted when an organizer or admin creates an event with seat inventory."""

    event_id: UUID
    organizer_id: int
    title: str
    seat_count: int


@dataclass(frozen=True, slots=True)
class SeatHeldEvent(DomainEvent):
    """Emitted when a seat is placed into a temporary reservation hold."""

    reservation_id: UUID
    event_id: UUID
    seat_id: UUID
    seat_code: str
    user_id: int
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class ReservationCancelledEvent(DomainEvent):
    """Emitted when an active seat hold is cancelled and released."""

    reservation_id: UUID
    event_id: UUID
    seat_id: UUID
    user_id: int
