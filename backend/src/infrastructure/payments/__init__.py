"""GoF Strategy, Adapter, Decorator, and Factory payment gateway implementations."""

from __future__ import annotations

from src.infrastructure.payments.decorators import InstrumentedPaymentGatewayDecorator
from src.infrastructure.payments.factory import PaymentGatewayFactory
from src.infrastructure.payments.gateways import ModernCardGateway, WalletGateway
from src.infrastructure.payments.legacy_adapter import LegacyBankPaymentAdapter
from src.infrastructure.payments.legacy_sdk import LegacyBankSDK

__all__ = [
    "InstrumentedPaymentGatewayDecorator",
    "LegacyBankPaymentAdapter",
    "LegacyBankSDK",
    "ModernCardGateway",
    "PaymentGatewayFactory",
    "WalletGateway",
]
