"""Seat entity delegating lifecycle transitions to the GoF State pattern."""

from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID

from src.domain.exceptions import ValidationError
from src.domain.states.seat_state import AvailableState, SeatState
from src.domain.value_objects.money import Money
from src.domain.value_objects.seat_code import SeatCode


@dataclass(slots=True)
class Seat:
    """Individual reservable seat with optimistic concurrency version tracking."""

    id: UUID
    event_id: UUID
    code: SeatCode
    price: Money
    state: SeatState = field(default_factory=AvailableState)
    version: int = 1

    def __post_init__(self) -> None:
        if not isinstance(self.version, int) or isinstance(self.version, bool) or self.version < 1:
            raise ValidationError("Seat version must be an integer >= 1.")

    @property
    def status(self) -> str:
        """Return the canonical name of the seat's current state."""
        return self.state.name

    def hold(self) -> None:
        """Delegate hold transition to current SeatState."""
        self.state = self.state.hold()

    def confirm(self) -> None:
        """Delegate confirm transition to current SeatState."""
        self.state = self.state.confirm()

    def release(self) -> None:
        """Delegate release transition to current SeatState."""
        self.state = self.state.release()

    def refund(self) -> None:
        """Delegate refund transition to current SeatState."""
        self.state = self.state.refund()
