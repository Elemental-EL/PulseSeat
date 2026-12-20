"""Reservation entity stub."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(slots=True)
class Reservation:
    """Time-bounded seat hold entity stub."""

    id: UUID
    event_id: UUID
    seat_id: UUID
    user_id: UUID
    expires_at: datetime
