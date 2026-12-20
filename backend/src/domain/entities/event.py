"""Event entity stub."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(slots=True)
class Event:
    """Ticketing event aggregate root stub."""

    id: UUID
    title: str
    venue_name: str
    starts_at: datetime
    sale_opens_at: datetime
    total_capacity: int
