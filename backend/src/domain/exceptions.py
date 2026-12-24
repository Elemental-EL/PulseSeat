"""Domain-specific exception hierarchy (100% pure Python)."""

from __future__ import annotations


class DomainError(Exception):
    """Base exception for all domain rule and invariant violations."""

    code: str = "DOMAIN_ERROR"

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class ValidationError(DomainError):
    """Raised when domain value object or aggregate invariants are violated."""

    code = "VALIDATION_ERROR"


class PermissionDeniedError(DomainError):
    """Raised when an actor lacks authorization for a domain operation."""

    code = "PERMISSION_DENIED"


class EntityNotFoundError(DomainError):
    """Raised when a requested domain aggregate cannot be resolved."""

    code = "ENTITY_NOT_FOUND"


class InvalidSeatTransitionError(DomainError):
    """Raised when attempting an illegal transition on a seat or reservation lifecycle."""

    code = "INVALID_SEAT_TRANSITION"


class SeatAlreadyLockedError(DomainError):
    """Raised when a distributed seat lock cannot be acquired due to active contention."""

    code = "SEAT_ALREADY_LOCKED"


class SeatUnavailableError(DomainError):
    """Raised when a seat cannot be reserved or loses an optimistic concurrency check."""

    code = "SEAT_UNAVAILABLE"


class ReservationExpiredError(DomainError):
    """Raised when attempting an operation against an expired temporary seat hold."""

    code = "RESERVATION_EXPIRED"
