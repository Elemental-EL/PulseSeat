"""Immutable input/output DTOs for seat reservation use cases."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from src.domain.value_objects.role import UserRole


@dataclass(frozen=True, slots=True)
class ReserveSeatInputDTO:
    """Inbound command payload for holding an available seat."""

    event_id: UUID
    seat_id: UUID
    user_id: int
    hold_ttl_seconds: int = 600


@dataclass(frozen=True, slots=True)
class CancelReservationInputDTO:
    """Inbound command payload for cancelling an active seat reservation."""

    reservation_id: UUID
    actor_user_id: int
    actor_role: UserRole


@dataclass(frozen=True, slots=True)
class ReservationDTO:
    """Outbound representation of a seat reservation."""

    id: UUID
    event_id: UUID
    seat_id: UUID
    user_id: int
    status: str
    expires_at: datetime
    created_at: datetime
