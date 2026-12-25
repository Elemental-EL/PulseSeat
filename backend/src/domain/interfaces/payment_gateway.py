"""Payment gateway and resolver ports supporting Strategy, Adapter, Factory, and Decorator."""

from __future__ import annotations

from abc import ABC, abstractmethod

from src.domain.value_objects.money import Money
from src.domain.value_objects.payment import PaymentProvider, PaymentResult


class PaymentGateway(ABC):
    """Abstract payment processing port."""

    @abstractmethod
    def charge(
        self,
        amount: Money,
        reference_id: str,
        metadata: dict[str, str],
    ) -> PaymentResult:
        """Charge the specified monetary amount and return a normalized PaymentResult."""

    @abstractmethod
    def refund(self, transaction_id: str, amount: Money) -> PaymentResult:
        """Refund a previously charged transaction."""


class PaymentGatewayResolver(ABC):
    """Abstract resolver decoupling application use cases from concrete gateway factories."""

    @abstractmethod
    def resolve(self, provider: PaymentProvider) -> PaymentGateway:
        """Resolve a PaymentGateway implementation for the requested provider."""
