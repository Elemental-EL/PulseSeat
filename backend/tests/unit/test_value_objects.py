"""Pure Python unit tests for Money and SeatCode domain value objects."""

from __future__ import annotations

import pytest

from src.domain.exceptions import ValidationError
from src.domain.value_objects.money import Money
from src.domain.value_objects.seat_code import SeatCode


class TestMoney:
    def test_valid_creation_and_formatting(self) -> None:
        price = Money(amount_cents=18050, currency="USD")
        assert price.amount_cents == 18050
        assert price.currency == "USD"
        assert str(price) == "USD 180.50"
        assert Money(0, "EUR").format() == "EUR 0.00"

    def test_arithmetic_operations(self) -> None:
        a = Money(1000, "USD")
        b = Money(250, "USD")
        assert a + b == Money(1250, "USD")
        assert a - b == Money(750, "USD")
        assert b.multiply(4) == Money(1000, "USD")
        assert b.multiply(0) == Money(0, "USD")

    @pytest.mark.parametrize(
        ("amount", "currency"),
        [
            (-1, "USD"),
            (10.5, "USD"),
            (True, "USD"),
            (False, "USD"),
            (100, "usd"),
            (100, "US"),
            (100, "USDD"),
            (100, "U1D"),
        ],
    )
    def test_invalid_construction_raises_validation_error(
        self, amount: object, currency: str
    ) -> None:
        with pytest.raises(ValidationError):
            Money(amount_cents=amount, currency=currency)  # type: ignore[arg-type]

    def test_currency_mismatch_and_negative_subtraction_rejected(self) -> None:
        usd = Money(500, "USD")
        eur = Money(500, "EUR")
        with pytest.raises(ValidationError, match="Currency mismatch"):
            _ = usd + eur
        with pytest.raises(ValidationError, match="Currency mismatch"):
            _ = usd - eur
        with pytest.raises(ValidationError, match="negative"):
            _ = Money(100, "USD") - Money(200, "USD")
        with pytest.raises(ValidationError, match="non-negative"):
            usd.multiply(-1)


class TestSeatCode:
    def test_valid_creation_and_canonical_string(self) -> None:
        code = SeatCode(section="VIP", row="A", number=12)
        assert str(code) == "VIP-A-12"
        parsed = SeatCode.parse("VIP-A-12")
        assert parsed == code

    @pytest.mark.parametrize(
        ("section", "row", "number"),
        [
            ("", "A", 1),
            ("vip", "A", 1),
            ("VIP-1", "A", 1),
            ("VIP", "a", 1),
            ("VIP", "A B", 1),
            ("VIP", "A", 0),
            ("VIP", "A", -5),
            ("VIP", "A", 10001),
            ("VIP", "A", True),
            ("A" * 17, "B", 1),
        ],
    )
    def test_invalid_seat_code_components_rejected(
        self, section: str, row: str, number: object
    ) -> None:
        with pytest.raises(ValidationError):
            SeatCode(section=section, row=row, number=number)  # type: ignore[arg-type]

    @pytest.mark.parametrize(
        "raw",
        ["", "VIP-A", "VIP-A-1-EXTRA", "VIP-A-abc", "VIP-A-0", "vip-A-1"],
    )
    def test_parse_invalid_string_rejected(self, raw: str) -> None:
        with pytest.raises(ValidationError):
            SeatCode.parse(raw)
