"""Order entity stub."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from src.domain.value_objects.money import Money


@dataclass(slots=True)
class Order:
    """Confirmed ticket purchase order entity stub."""

    id: UUID
    reservation_id: UUID
    user_id: UUID
    total_amount: Money
    created_at: datetime
