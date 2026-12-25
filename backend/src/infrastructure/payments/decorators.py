"""GoF Decorator adding Prometheus metrics and structlog telemetry around any PaymentGateway."""

from __future__ import annotations

import time

import structlog

from src.domain.interfaces.payment_gateway import PaymentGateway
from src.domain.value_objects.money import Money
from src.domain.value_objects.payment import PaymentProvider, PaymentResult
from src.infrastructure.observability.metrics import (
    PAYMENT_DURATION_SECONDS,
    PAYMENT_REQUESTS_TOTAL,
)

logger = structlog.get_logger("pulseseat.payments")


class InstrumentedPaymentGatewayDecorator(PaymentGateway):
    """Wraps a PaymentGateway with latency histograms, counters, and structured logs."""

    def __init__(self, *, wrapped: PaymentGateway, provider: PaymentProvider) -> None:
        self._wrapped = wrapped
        self._provider = provider

    def charge(
        self,
        amount: Money,
        reference_id: str,
        metadata: dict[str, str],
    ) -> PaymentResult:
        started = time.perf_counter()
        try:
            result = self._wrapped.charge(amount, reference_id, metadata)
        except Exception:
            elapsed = time.perf_counter() - started
            PAYMENT_DURATION_SECONDS.labels(provider=self._provider.value).observe(elapsed)
            PAYMENT_REQUESTS_TOTAL.labels(
                provider=self._provider.value, operation="charge", outcome="error"
            ).inc()
            logger.exception(
                "payment_charge_error",
                provider=self._provider.value,
                reference_id=reference_id,
                duration_ms=round(elapsed * 1000.0, 2),
            )
            raise

        elapsed = time.perf_counter() - started
        outcome = "success" if result.success else "failure"
        PAYMENT_DURATION_SECONDS.labels(provider=self._provider.value).observe(elapsed)
        PAYMENT_REQUESTS_TOTAL.labels(
            provider=self._provider.value, operation="charge", outcome=outcome
        ).inc()
        logger.info(
            "payment_charge_completed",
            provider=self._provider.value,
            reference_id=reference_id,
            amount_cents=amount.amount_cents,
            currency=amount.currency,
            outcome=outcome,
            duration_ms=round(elapsed * 1000.0, 2),
        )
        return result

    def refund(self, transaction_id: str, amount: Money) -> PaymentResult:
        started = time.perf_counter()
        try:
            result = self._wrapped.refund(transaction_id, amount)
        except Exception:
            elapsed = time.perf_counter() - started
            PAYMENT_DURATION_SECONDS.labels(provider=self._provider.value).observe(elapsed)
            PAYMENT_REQUESTS_TOTAL.labels(
                provider=self._provider.value, operation="refund", outcome="error"
            ).inc()
            logger.exception(
                "payment_refund_error",
                provider=self._provider.value,
                transaction_id=transaction_id,
                duration_ms=round(elapsed * 1000.0, 2),
            )
            raise

        elapsed = time.perf_counter() - started
        outcome = "success" if result.success else "failure"
        PAYMENT_DURATION_SECONDS.labels(provider=self._provider.value).observe(elapsed)
        PAYMENT_REQUESTS_TOTAL.labels(
            provider=self._provider.value, operation="refund", outcome=outcome
        ).inc()
        logger.info(
            "payment_refund_completed",
            provider=self._provider.value,
            transaction_id=transaction_id,
            amount_cents=amount.amount_cents,
            currency=amount.currency,
            outcome=outcome,
            duration_ms=round(elapsed * 1000.0, 2),
        )
        return result
