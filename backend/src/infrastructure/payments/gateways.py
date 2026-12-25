"""Concrete modern payment gateway strategies (card and internal wallet)."""

from __future__ import annotations

from uuid import uuid4

from src.domain.interfaces.payment_gateway import PaymentGateway
from src.domain.value_objects.money import Money
from src.domain.value_objects.payment import PaymentProvider, PaymentResult


def _should_simulate_decline(reference_id: str, metadata: dict[str, str]) -> bool:
    if metadata.get("simulate_decline") == "true":
        return True
    if metadata.get("idempotency_key", "").startswith("decline-"):
        return True
    return reference_id.startswith("decline:")


class ModernCardGateway(PaymentGateway):
    """GoF Strategy implementing a modern REST/JSON card payment processor."""

    def charge(
        self,
        amount: Money,
        reference_id: str,
        metadata: dict[str, str],
    ) -> PaymentResult:
        if _should_simulate_decline(reference_id, metadata):
            return PaymentResult(
                success=False,
                provider=PaymentProvider.MODERN_CARD,
                transaction_id="",
                failure_reason="Card declined by issuer.",
            )
        return PaymentResult(
            success=True,
            provider=PaymentProvider.MODERN_CARD,
            transaction_id=f"CARD-{uuid4().hex[:12].upper()}",
        )

    def refund(self, transaction_id: str, amount: Money) -> PaymentResult:
        return PaymentResult(
            success=True,
            provider=PaymentProvider.MODERN_CARD,
            transaction_id=f"RFND-{transaction_id}",
        )


class WalletGateway(PaymentGateway):
    """GoF Strategy implementing an instant internal PulseSeat wallet processor."""

    def charge(
        self,
        amount: Money,
        reference_id: str,
        metadata: dict[str, str],
    ) -> PaymentResult:
        if _should_simulate_decline(reference_id, metadata):
            return PaymentResult(
                success=False,
                provider=PaymentProvider.WALLET,
                transaction_id="",
                failure_reason="Insufficient wallet balance.",
            )
        return PaymentResult(
            success=True,
            provider=PaymentProvider.WALLET,
            transaction_id=f"WAL-{uuid4().hex[:12].upper()}",
        )

    def refund(self, transaction_id: str, amount: Money) -> PaymentResult:
        return PaymentResult(
            success=True,
            provider=PaymentProvider.WALLET,
            transaction_id=f"RFND-{transaction_id}",
        )
