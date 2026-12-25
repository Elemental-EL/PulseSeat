"""GoF Object Adapter translating PaymentGateway calls to LegacyBankSDK."""

from __future__ import annotations

from src.domain.interfaces.payment_gateway import PaymentGateway
from src.domain.value_objects.money import Money
from src.domain.value_objects.payment import PaymentProvider, PaymentResult
from src.infrastructure.payments.legacy_sdk import LegacyBankSDK


class LegacyBankPaymentAdapter(PaymentGateway):
    """Adapts LegacyBankSDK.make_tx/reverse_tx to the clean PaymentGateway port."""

    def __init__(self, *, sdk: LegacyBankSDK) -> None:
        self._sdk = sdk

    def charge(
        self,
        amount: Money,
        reference_id: str,
        metadata: dict[str, str],
    ) -> PaymentResult:
        simulate_decline = metadata.get("simulate_decline") == "true" or metadata.get(
            "idempotency_key", ""
        ).startswith("decline-")
        ref_code = f"DECLINE-{reference_id}" if simulate_decline else reference_id
        raw = self._sdk.make_tx(amount.amount_cents, ref_code)
        if raw.get("rc") == "00":
            return PaymentResult(
                success=True,
                provider=PaymentProvider.LEGACY_BANK,
                transaction_id=raw["auth_id"],
            )
        return PaymentResult(
            success=False,
            provider=PaymentProvider.LEGACY_BANK,
            transaction_id="",
            failure_reason=f"Legacy bank error rc={raw.get('rc')}: {raw.get('err', 'UNKNOWN')}",
        )

    def refund(self, transaction_id: str, amount: Money) -> PaymentResult:
        raw = self._sdk.reverse_tx(transaction_id, amount.amount_cents)
        if raw.get("rc") == "00":
            return PaymentResult(
                success=True,
                provider=PaymentProvider.LEGACY_BANK,
                transaction_id=raw["rev_id"],
            )
        return PaymentResult(
            success=False,
            provider=PaymentProvider.LEGACY_BANK,
            transaction_id="",
            failure_reason=f"Legacy bank refund error rc={raw.get('rc')}: "
            f"{raw.get('err', 'UNKNOWN')}",
        )
