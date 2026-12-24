"""Immutable DTOs for event creation, catalog listings, and seat maps."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from src.domain.entities.event import EventStatus
from src.domain.value_objects.role import UserRole


@dataclass(frozen=True, slots=True)
class SeatTierSpecDTO:
    """Seat inventory generation specification for a single pricing tier/section."""

    section: str
    rows: tuple[str, ...]
    seats_per_row: int
    price_cents: int
    currency: str = "USD"


@dataclass(frozen=True, slots=True)
class CreateEventInputDTO:
    """Inbound command payload for creating an event and generating seat inventory."""

    organizer_id: int
    actor_role: UserRole
    title: str
    description: str
    venue: str
    starts_at: datetime
    sale_starts_at: datetime
    tiers: tuple[SeatTierSpecDTO, ...]
    status: EventStatus = EventStatus.PUBLISHED


@dataclass(frozen=True, slots=True)
class EventSummaryDTO:
    """Outbound summary representation of an event with seat availability counts."""

    id: UUID
    title: str
    description: str
    venue: str
    starts_at: datetime
    sale_starts_at: datetime
    organizer_id: int
    status: str
    created_at: datetime
    total_seats: int
    available_seats: int


@dataclass(frozen=True, slots=True)
class SeatItemDTO:
    """Outbound representation of a single venue seat."""

    id: UUID
    code: str
    section: str
    row: str
    number: int
    price_cents: int
    currency: str
    status: str


@dataclass(frozen=True, slots=True)
class EventSeatMapDTO:
    """Outbound event detail paired with its deterministically sorted seat map."""

    event: EventSummaryDTO
    seats: tuple[SeatItemDTO, ...]
