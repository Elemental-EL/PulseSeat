"""Immutable verifiable TicketCode value object for QR rendering."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from uuid import UUID

from src.domain.exceptions import ValidationError
from src.domain.value_objects.seat_code import SeatCode

_TICKET_CODE_PATTERN = re.compile(
    r"^PS-[A-F0-9]{8}-[A-Z0-9]{1,16}-[A-Z0-9]{1,16}-\d{1,5}-[A-F0-9]{8}$"
)


@dataclass(frozen=True, slots=True)
class TicketCode:
    """Immutable ticket code formatted as 'PS-<SHORT_EVENT>-<SEAT_CODE>-<8HEX>'."""

    value: str

    def __post_init__(self) -> None:
        if not isinstance(self.value, str) or not _TICKET_CODE_PATTERN.match(self.value):
            raise ValidationError(
                f"Invalid ticket code format: {self.value!r}. "
                "Expected 'PS-<8HEX>-<SECTION>-<ROW>-<NUMBER>-<8HEX>'."
            )

    def __str__(self) -> str:
        return self.value

    @classmethod
    def generate(cls, *, event_id: UUID, seat_code: SeatCode, order_id: UUID) -> TicketCode:
        """Deterministically derive a verifiable TicketCode from order, event, and seat."""
        short_event = event_id.hex[:8].upper()
        digest = (
            hashlib.sha256(f"{order_id}:{event_id}:{seat_code}".encode("ascii"))
            .hexdigest()[:8]
            .upper()
        )
        return cls(value=f"PS-{short_event}-{seat_code}-{digest}")
