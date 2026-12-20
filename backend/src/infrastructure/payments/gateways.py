"""Payment gateway Strategy, Legacy Adapter, and Factory Method stubs."""

from __future__ import annotations

from uuid import UUID

from src.domain.interfaces.payment_gateway import PaymentGateway, PaymentReceipt
from src.domain.value_objects.money import Money


class ModernStripePaymentStrategy(PaymentGateway):
    """GoF Strategy implementation targeting a modern REST/JSON payment processor."""

    def authorize(self, *, order_id: UUID, amount: Money, idempotency_key: str) -> PaymentReceipt:
        raise NotImplementedError(f"ModernStripePaymentStrategy.authorize stub ({order_id}).")

    def capture(self, *, provider_reference: str) -> PaymentReceipt:
        raise NotImplementedError(
            f"ModernStripePaymentStrategy.capture stub ({provider_reference})."
        )

    def refund(self, *, provider_reference: str, amount: Money) -> PaymentReceipt:
        raise NotImplementedError(
            f"ModernStripePaymentStrategy.refund stub ({provider_reference})."
        )


class LegacyBankXmlClientStub:
    """Simulated incompatible third-party legacy XML/SOAP banking client interface."""

    def submit_xml_envelope(self, xml_payload: str) -> str:
        raise NotImplementedError("LegacyBankXmlClientStub.submit_xml_envelope stub.")


class LegacySoapPaymentAdapter(PaymentGateway):
    """GoF Adapter translating `PaymentGateway` calls to `LegacyBankXmlClientStub`."""

    def __init__(self, *, adaptee: LegacyBankXmlClientStub) -> None:
        self._adaptee = adaptee

    def authorize(self, *, order_id: UUID, amount: Money, idempotency_key: str) -> PaymentReceipt:
        raise NotImplementedError(f"LegacySoapPaymentAdapter.authorize stub ({order_id}).")

    def capture(self, *, provider_reference: str) -> PaymentReceipt:
        raise NotImplementedError(f"LegacySoapPaymentAdapter.capture stub ({provider_reference}).")

    def refund(self, *, provider_reference: str, amount: Money) -> PaymentReceipt:
        raise NotImplementedError(f"LegacySoapPaymentAdapter.refund stub ({provider_reference}).")


class PaymentGatewayFactory:
    """GoF Factory creating the configured `PaymentGateway` strategy/adapter."""

    @staticmethod
    def create(provider_name: str) -> PaymentGateway:
        normalized = provider_name.strip().lower()
        if normalized == "modern_stripe":
            return ModernStripePaymentStrategy()
        if normalized == "legacy_soap":
            return LegacySoapPaymentAdapter(adaptee=LegacyBankXmlClientStub())
        raise ValueError(f"Unsupported payment gateway provider: {provider_name!r}")
