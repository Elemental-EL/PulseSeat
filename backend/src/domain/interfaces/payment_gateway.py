"""Payment gateway port supporting GoF Strategy and Adapter implementations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from uuid import UUID

from src.domain.value_objects.money import Money


@dataclass(frozen=True, slots=True)
class PaymentReceipt:
    """Immutable authorization/capture receipt returned by a payment provider."""

    provider_reference: str
    authorized_amount: Money


class PaymentGateway(ABC):
    """Abstract payment processing port."""

    @abstractmethod
    def authorize(self, *, order_id: UUID, amount: Money, idempotency_key: str) -> PaymentReceipt:
        """Authorize funds for a pending order without double-charging."""

    @abstractmethod
    def capture(self, *, provider_reference: str) -> PaymentReceipt:
        """Capture previously authorized funds."""

    @abstractmethod
    def refund(self, *, provider_reference: str, amount: Money) -> PaymentReceipt:
        """Issue a full or partial refund against a captured transaction."""
