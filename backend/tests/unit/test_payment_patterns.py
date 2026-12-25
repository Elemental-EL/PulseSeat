"""Unit tests for GoF Strategy, Adapter, Factory, and Decorator payment patterns."""

from __future__ import annotations

import pytest

from src.domain.value_objects.money import Money
from src.domain.value_objects.payment import PaymentProvider
from src.infrastructure.observability.metrics import (
    PAYMENT_DURATION_SECONDS,
    PAYMENT_REQUESTS_TOTAL,
)
from src.infrastructure.payments.decorators import InstrumentedPaymentGatewayDecorator
from src.infrastructure.payments.factory import PaymentGatewayFactory
from src.infrastructure.payments.gateways import ModernCardGateway, WalletGateway
from src.infrastructure.payments.legacy_adapter import LegacyBankPaymentAdapter
from src.infrastructure.payments.legacy_sdk import LegacyBankSDK


def _counter_value(provider: str, operation: str, outcome: str) -> float:
    return float(
        PAYMENT_REQUESTS_TOTAL.labels(
            provider=provider, operation=operation, outcome=outcome
        )._value.get()
    )


def _histogram_count(provider: str) -> float:
    for metric in PAYMENT_DURATION_SECONDS.collect():
        for sample in metric.samples:
            if (
                sample.name == "pulseseat_payment_duration_seconds_count"
                and sample.labels.get("provider") == provider
            ):
                return float(sample.value)
    return 0.0


def test_legacy_bank_adapter_translates_success_and_error_codes() -> None:
    adapter = LegacyBankPaymentAdapter(sdk=LegacyBankSDK())
    amount = Money(amount_cents=15000, currency="USD")

    ok_charge = adapter.charge(amount, reference_id="res-123", metadata={})
    assert ok_charge.success is True
    assert ok_charge.provider == PaymentProvider.LEGACY_BANK
    assert ok_charge.transaction_id.startswith("LEG-")

    ok_refund = adapter.refund(ok_charge.transaction_id, amount)
    assert ok_refund.success is True
    assert ok_refund.transaction_id.startswith("REV-LEG-")

    declined = adapter.charge(amount, reference_id="res-124", metadata={"simulate_decline": "true"})
    assert declined.success is False
    assert declined.failure_reason is not None
    assert "rc=51" in declined.failure_reason

    bad_refund = adapter.refund("INVALID-ID", amount)
    assert bad_refund.success is False
    assert bad_refund.failure_reason is not None
    assert "rc=12" in bad_refund.failure_reason


def test_modern_card_and_wallet_strategies() -> None:
    amount = Money(amount_cents=5000, currency="USD")
    for gateway, expected_provider in (
        (ModernCardGateway(), PaymentProvider.MODERN_CARD),
        (WalletGateway(), PaymentProvider.WALLET),
    ):
        charged = gateway.charge(amount, reference_id="ref-1", metadata={})
        assert charged.success is True
        assert charged.provider == expected_provider
        refunded = gateway.refund(charged.transaction_id, amount)
        assert refunded.success is True
        declined = gateway.charge(
            amount, reference_id="ref-2", metadata={"idempotency_key": "decline-abc"}
        )
        assert declined.success is False


@pytest.mark.parametrize("provider", list(PaymentProvider))
def test_factory_returns_instrumented_decorator_and_records_metrics(
    provider: PaymentProvider,
) -> None:
    factory = PaymentGatewayFactory()
    gateway = factory.resolve(provider)
    assert isinstance(gateway, InstrumentedPaymentGatewayDecorator)

    before_charge = _counter_value(provider.value, "charge", "success")
    before_hist = _histogram_count(provider.value)

    result = gateway.charge(Money(2500, "USD"), reference_id="ref-ok", metadata={})
    assert result.success is True

    assert _counter_value(provider.value, "charge", "success") == before_charge + 1.0
    assert _histogram_count(provider.value) == before_hist + 1.0
