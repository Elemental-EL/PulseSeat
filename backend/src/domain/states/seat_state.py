"""GoF State pattern base abstraction for Seat lifecycle transitions."""

from __future__ import annotations

from abc import ABC, abstractmethod
from enum import StrEnum


class SeatStatus(StrEnum):
    """Canonical lifecycle statuses for an event seat."""

    AVAILABLE = "available"
    HELD = "held"
    SOLD = "sold"
    BLOCKED = "blocked"


class SeatState(ABC):
    """Abstract State contract governing legal seat lifecycle transitions."""

    @property
    @abstractmethod
    def status(self) -> SeatStatus:
        """Return the canonical enum value corresponding to this state."""

    @abstractmethod
    def hold(self) -> SeatState:
        """Transition the seat into a temporary reservation hold."""

    @abstractmethod
    def confirm_sale(self) -> SeatState:
        """Transition a held seat into a permanently sold state."""

    @abstractmethod
    def release(self) -> SeatState:
        """Release a held seat back to general availability."""
