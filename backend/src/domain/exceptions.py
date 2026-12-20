"""Domain-specific exception hierarchy (100% pure Python)."""

from __future__ import annotations


class DomainError(Exception):
    """Base exception for all domain rule and invariant violations."""


class EntityNotFoundError(DomainError):
    """Raised when a requested domain aggregate cannot be resolved."""


class SeatConcurrencyConflictError(DomainError):
    """Raised when a seat lock or optimistic version check loses a race."""


class InvalidSeatStateTransitionError(DomainError):
    """Raised when attempting an illegal transition on a seat state machine."""


class ReservationExpiredError(DomainError):
    """Raised when attempting checkout against an expired temporary seat hold."""


class PaymentAuthorizationError(DomainError):
    """Raised when a payment gateway declines or fails authorization."""
