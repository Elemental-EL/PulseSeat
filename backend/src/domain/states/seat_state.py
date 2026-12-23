"""GoF State pattern implementation for Seat lifecycle transitions."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum

from src.domain.exceptions import InvalidSeatTransitionError, ValidationError


class SeatStatus(StrEnum):
    """Canonical lifecycle statuses for an event seat."""

    AVAILABLE = "AVAILABLE"
    HELD = "HELD"
    CONFIRMED = "CONFIRMED"
    REFUNDED = "REFUNDED"


class SeatState(ABC):
    """Abstract State contract governing legal seat lifecycle transitions."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the canonical state name matching SeatStatus."""

    def hold(self) -> SeatState:
        """Transition seat into a temporary reservation hold."""
        raise InvalidSeatTransitionError(f"Cannot hold seat in '{self.name}' state.")

    def confirm(self) -> SeatState:
        """Transition held seat into a permanently confirmed sale."""
        raise InvalidSeatTransitionError(f"Cannot confirm seat in '{self.name}' state.")

    def release(self) -> SeatState:
        """Release held seat back to general availability."""
        raise InvalidSeatTransitionError(f"Cannot release seat in '{self.name}' state.")

    def refund(self) -> SeatState:
        """Refund a confirmed seat into terminal refunded state."""
        raise InvalidSeatTransitionError(f"Cannot refund seat in '{self.name}' state.")


@dataclass(frozen=True, slots=True)
class AvailableState(SeatState):
    """Seat is open for temporary reservation hold."""

    @property
    def name(self) -> str:
        return SeatStatus.AVAILABLE.value

    def hold(self) -> SeatState:
        return _HELD_STATE


@dataclass(frozen=True, slots=True)
class HeldState(SeatState):
    """Seat is temporarily reserved pending checkout confirmation or expiry."""

    @property
    def name(self) -> str:
        return SeatStatus.HELD.value

    def confirm(self) -> SeatState:
        return _CONFIRMED_STATE

    def release(self) -> SeatState:
        return _AVAILABLE_STATE


@dataclass(frozen=True, slots=True)
class ConfirmedState(SeatState):
    """Seat purchase has been confirmed."""

    @property
    def name(self) -> str:
        return SeatStatus.CONFIRMED.value

    def refund(self) -> SeatState:
        return _REFUNDED_STATE


@dataclass(frozen=True, slots=True)
class RefundedState(SeatState):
    """Terminal state representing a refunded seat."""

    @property
    def name(self) -> str:
        return SeatStatus.REFUNDED.value


_AVAILABLE_STATE = AvailableState()
_HELD_STATE = HeldState()
_CONFIRMED_STATE = ConfirmedState()
_REFUNDED_STATE = RefundedState()

_STATES_BY_NAME: dict[str, SeatState] = {
    SeatStatus.AVAILABLE.value: _AVAILABLE_STATE,
    SeatStatus.HELD.value: _HELD_STATE,
    SeatStatus.CONFIRMED.value: _CONFIRMED_STATE,
    SeatStatus.REFUNDED.value: _REFUNDED_STATE,
}


def state_from_name(name: str) -> SeatState:
    """Hydrate a concrete SeatState singleton from a persisted status string."""
    if not isinstance(name, str):
        raise ValidationError(f"Unknown seat state: {name!r}")
    normalized = name.strip().upper()
    state = _STATES_BY_NAME.get(normalized)
    if state is None:
        raise ValidationError(f"Unknown seat state: {name!r}")
    return state
