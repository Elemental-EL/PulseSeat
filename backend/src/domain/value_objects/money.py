"""Money value object stub."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class Money:
    """Immutable monetary value object pairing fixed-point amount and ISO-4217 currency."""

    amount: Decimal
    currency: str = "USD"
