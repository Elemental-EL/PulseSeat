"""Seat entity stub."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from src.domain.states.seat_state import SeatStatus
from src.domain.value_objects.money import Money
from src.domain.value_objects.seat_code import SeatCode


@dataclass(slots=True)
class Seat:
    """Individual reservable seat entity stub."""

    id: UUID
    event_id: UUID
    code: SeatCode
    price: Money
    status: SeatStatus = SeatStatus.AVAILABLE
    version: int = 0
