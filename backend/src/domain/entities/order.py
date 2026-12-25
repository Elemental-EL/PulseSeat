"""Order entity enforcing payment and refund lifecycle invariants (pure Python)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from src.domain.exceptions import InvalidOrderTransitionError, ValidationError
from src.domain.value_objects.money import Money
from src.domain.value_objects.payment import PaymentProvider
from src.domain.value_objects.ticket_code import TicketCode


class OrderStatus(StrEnum):
    """Canonical lifecycle statuses for a ticket purchase order."""

    PENDING = "PENDING"
    PAID = "PAID"
    FAILED = "FAILED"
    REFUNDED = "REFUNDED"


@dataclass(slots=True)
class Order:
    """Ticket purchase order linked to a seat reservation and idempotency key."""

    id: UUID
    reservation_id: UUID
    event_id: UUID
    seat_id: UUID
    user_id: int
    amount: Money
    provider: PaymentProvider
    status: OrderStatus
    transaction_id: str | None
    ticket_code: TicketCode | None
    idempotency_key: str
    created_at: datetime
    updated_at: datetime

    def __post_init__(self) -> None:
        if not isinstance(self.user_id, int) or isinstance(self.user_id, bool) or self.user_id <= 0:
            raise ValidationError("user_id must be a positive integer.")
        if not isinstance(self.idempotency_key, str) or not self.idempotency_key.strip():
            raise ValidationError("idempotency_key must be a non-empty string.")
        if self.created_at.tzinfo is None or self.updated_at.tzinfo is None:
            raise ValidationError("Order timestamps must be timezone-aware.")
        if self.status == OrderStatus.PAID and (
            not (self.transaction_id and self.transaction_id.strip()) or self.ticket_code is None
        ):
            raise ValidationError("PAID order requires both transaction_id and ticket_code.")

    def mark_paid(self, *, transaction_id: str, ticket_code: TicketCode, now: datetime) -> None:
        """Transition a PENDING order to PAID with confirmed transaction and ticket code."""
        if self.status != OrderStatus.PENDING:
            raise InvalidOrderTransitionError(
                f"Cannot mark order as PAID from '{self.status}' status."
            )
        if not isinstance(transaction_id, str) or not transaction_id.strip():
            raise ValidationError("transaction_id must be a non-empty string.")
        if now.tzinfo is None:
            raise ValidationError("Timestamp must be timezone-aware.")
        self.status = OrderStatus.PAID
        self.transaction_id = transaction_id
        self.ticket_code = ticket_code
        self.updated_at = now

    def mark_failed(self, *, now: datetime) -> None:
        """Transition a PENDING order to FAILED after payment decline or error."""
        if self.status != OrderStatus.PENDING:
            raise InvalidOrderTransitionError(
                f"Cannot mark order as FAILED from '{self.status}' status."
            )
        if now.tzinfo is None:
            raise ValidationError("Timestamp must be timezone-aware.")
        self.status = OrderStatus.FAILED
        self.updated_at = now

    def mark_refunded(self, *, now: datetime) -> None:
        """Transition a PAID order to REFUNDED."""
        if self.status != OrderStatus.PAID:
            raise InvalidOrderTransitionError(
                f"Cannot refund order in '{self.status}' status; only PAID orders are refundable."
            )
        if now.tzinfo is None:
            raise ValidationError("Timestamp must be timezone-aware.")
        self.status = OrderStatus.REFUNDED
        self.updated_at = now
