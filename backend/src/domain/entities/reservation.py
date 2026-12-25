"""Reservation entity representing a time-bounded seat hold (pure Python)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from src.domain.exceptions import (
    InvalidSeatTransitionError,
    ReservationExpiredError,
    ValidationError,
)


class ReservationStatus(StrEnum):
    """Canonical lifecycle statuses for a temporary seat reservation."""

    ACTIVE = "ACTIVE"
    CONFIRMED = "CONFIRMED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


@dataclass(slots=True)
class Reservation:
    """Time-bounded seat hold owned by a user."""

    id: UUID
    event_id: UUID
    seat_id: UUID
    user_id: int
    status: ReservationStatus
    expires_at: datetime
    created_at: datetime

    def __post_init__(self) -> None:
        if not isinstance(self.user_id, int) or isinstance(self.user_id, bool) or self.user_id <= 0:
            raise ValidationError("user_id must be a positive integer.")
        if self.expires_at.tzinfo is None or self.created_at.tzinfo is None:
            raise ValidationError("Reservation timestamps must be timezone-aware.")
        if self.expires_at <= self.created_at:
            raise ValidationError("expires_at must be strictly after created_at.")

    def is_expired(self, now: datetime) -> bool:
        """Return True if the reservation hold deadline has passed."""
        return now > self.expires_at

    def confirm(self) -> None:
        """Transition an active reservation to CONFIRMED upon successful checkout."""
        if self.status == ReservationStatus.EXPIRED:
            raise ReservationExpiredError("Cannot confirm an expired reservation.")
        if self.status != ReservationStatus.ACTIVE:
            raise InvalidSeatTransitionError(
                f"Cannot confirm reservation in '{self.status}' status."
            )
        self.status = ReservationStatus.CONFIRMED

    def expire(self) -> None:
        """Transition an active reservation to EXPIRED."""
        if self.status != ReservationStatus.ACTIVE:
            raise InvalidSeatTransitionError(
                f"Cannot expire reservation in '{self.status}' status."
            )
        self.status = ReservationStatus.EXPIRED

    def cancel(self) -> None:
        """Transition an active reservation to CANCELLED."""
        if self.status == ReservationStatus.EXPIRED:
            raise ReservationExpiredError("Cannot cancel an expired reservation.")
        if self.status != ReservationStatus.ACTIVE:
            raise InvalidSeatTransitionError(
                f"Cannot cancel reservation in '{self.status}' status."
            )
        self.status = ReservationStatus.CANCELLED
