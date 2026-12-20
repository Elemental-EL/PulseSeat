"""Immutable input/output DTOs for seat reservation use cases."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ReserveSeatInputDTO:
    """Inbound command payload for holding an available seat."""

    event_id: UUID
    seat_id: UUID
    user_id: UUID


@dataclass(frozen=True, slots=True)
class ReserveSeatOutputDTO:
    """Outbound response payload describing a newly created seat hold."""

    reservation_id: UUID
    expires_at: datetime
