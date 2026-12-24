"""Immutable integer-cent Money value object (pure Python)."""

from __future__ import annotations

from dataclasses import dataclass

from src.domain.exceptions import ValidationError


@dataclass(frozen=True, slots=True)
class Money:
    """Monetary value object using minor integer units (cents) to avoid float rounding."""

    amount_cents: int
    currency: str = "USD"

    def __post_init__(self) -> None:
        if not isinstance(self.amount_cents, int) or isinstance(self.amount_cents, bool):
            raise ValidationError("amount_cents must be an integer.")
        if self.amount_cents < 0:
            raise ValidationError("amount_cents cannot be negative.")
        if (
            not isinstance(self.currency, str)
            or len(self.currency) != 3
            or not self.currency.isascii()
            or not self.currency.isalpha()
            or not self.currency.isupper()
        ):
            raise ValidationError("currency must be a 3-letter uppercase ISO-4217 code.")

    def __add__(self, other: Money) -> Money:
        if not isinstance(other, Money):
            raise ValidationError("Can only add Money to Money.")
        if self.currency != other.currency:
            raise ValidationError(f"Currency mismatch: {self.currency} vs {other.currency}.")
        return Money(amount_cents=self.amount_cents + other.amount_cents, currency=self.currency)

    def __sub__(self, other: Money) -> Money:
        if not isinstance(other, Money):
            raise ValidationError("Can only subtract Money from Money.")
        if self.currency != other.currency:
            raise ValidationError(f"Currency mismatch: {self.currency} vs {other.currency}.")
        if self.amount_cents < other.amount_cents:
            raise ValidationError("Subtraction would result in negative Money amount.")
        return Money(amount_cents=self.amount_cents - other.amount_cents, currency=self.currency)

    def multiply(self, quantity: int) -> Money:
        """Return a new Money value scaled by a non-negative integer quantity."""
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity < 0:
            raise ValidationError("quantity must be a non-negative integer.")
        return Money(amount_cents=self.amount_cents * quantity, currency=self.currency)

    def format(self) -> str:
        """Return canonical formatted string (e.g. 'USD 180.00')."""
        return f"{self.currency} {self.amount_cents // 100}.{self.amount_cents % 100:02d}"

    def __str__(self) -> str:
        return self.format()
