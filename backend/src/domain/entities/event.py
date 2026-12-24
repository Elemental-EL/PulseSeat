"""Event aggregate root entity (pure Python)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from src.domain.exceptions import SeatUnavailableError, ValidationError


class EventStatus(StrEnum):
    """Canonical lifecycle statuses for an event."""

    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    SOLD_OUT = "SOLD_OUT"
    CANCELLED = "CANCELLED"


@dataclass(slots=True)
class Event:
    """Ticketing event aggregate root enforcing publication and sale-window invariants."""

    id: UUID
    title: str
    description: str
    venue: str
    starts_at: datetime
    sale_starts_at: datetime
    organizer_id: int
    status: EventStatus
    created_at: datetime

    def __post_init__(self) -> None:
        if not isinstance(self.title, str) or not self.title.strip():
            raise ValidationError("Event title must not be empty.")
        if not isinstance(self.venue, str) or not self.venue.strip():
            raise ValidationError("Event venue must not be empty.")
        if (
            not isinstance(self.organizer_id, int)
            or isinstance(self.organizer_id, bool)
            or self.organizer_id <= 0
        ):
            raise ValidationError("organizer_id must be a positive integer.")
        if (
            self.starts_at.tzinfo is None
            or self.sale_starts_at.tzinfo is None
            or self.created_at.tzinfo is None
        ):
            raise ValidationError("Event timestamps must be timezone-aware.")
        if self.sale_starts_at > self.starts_at:
            raise ValidationError("sale_starts_at must not be after starts_at.")

    def ensure_reservable(self, now: datetime) -> None:
        """Raise SeatUnavailableError if seats cannot currently be reserved for this event."""
        if self.status != EventStatus.PUBLISHED:
            raise SeatUnavailableError(
                f"Event '{self.title}' is not open for reservations (status={self.status})."
            )
        if now < self.sale_starts_at:
            raise SeatUnavailableError(f"Ticket sales for '{self.title}' have not started yet.")
        if now >= self.starts_at:
            raise SeatUnavailableError(f"Event '{self.title}' has already started or ended.")
