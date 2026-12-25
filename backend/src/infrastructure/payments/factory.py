"""GoF Factory implementing PaymentGatewayResolver with instrumentation decorator."""

from __future__ import annotations

from src.domain.exceptions import ValidationError
from src.domain.interfaces.payment_gateway import PaymentGateway, PaymentGatewayResolver
from src.domain.value_objects.payment import PaymentProvider
from src.infrastructure.payments.decorators import InstrumentedPaymentGatewayDecorator
from src.infrastructure.payments.gateways import ModernCardGateway, WalletGateway
from src.infrastructure.payments.legacy_adapter import LegacyBankPaymentAdapter
from src.infrastructure.payments.legacy_sdk import LegacyBankSDK


class PaymentGatewayFactory(PaymentGatewayResolver):
    """Resolves PaymentProvider enum values to decorated PaymentGateway strategies/adapters."""

    def resolve(self, provider: PaymentProvider) -> PaymentGateway:
        gateway: PaymentGateway
        if provider == PaymentProvider.MODERN_CARD:
            gateway = ModernCardGateway()
        elif provider == PaymentProvider.WALLET:
            gateway = WalletGateway()
        elif provider == PaymentProvider.LEGACY_BANK:
            gateway = LegacyBankPaymentAdapter(sdk=LegacyBankSDK())
        else:
            raise ValidationError(f"Unsupported payment provider: {provider!r}")

        return InstrumentedPaymentGatewayDecorator(wrapped=gateway, provider=provider)
