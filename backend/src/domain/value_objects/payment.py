"""Payment provider enumeration and immutable payment result value object."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from src.domain.exceptions import ValidationError


class PaymentProvider(StrEnum):
    """Supported payment processing providers."""

    MODERN_CARD = "modern_card"
    WALLET = "wallet"
    LEGACY_BANK = "legacy_bank"


@dataclass(frozen=True, slots=True)
class PaymentResult:
    """Normalized immutable outcome returned by any PaymentGateway implementation."""

    success: bool
    provider: PaymentProvider
    transaction_id: str
    failure_reason: str | None = None

    def __post_init__(self) -> None:
        if self.success and not self.transaction_id.strip():
            raise ValidationError("Successful payment requires a non-empty transaction_id.")
        if not self.success and not (self.failure_reason and self.failure_reason.strip()):
            raise ValidationError("Failed payment requires a non-empty failure_reason.")
