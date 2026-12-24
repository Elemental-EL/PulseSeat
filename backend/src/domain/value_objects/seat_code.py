"""Immutable SeatCode value object (pure Python)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from src.domain.exceptions import ValidationError

_SEGMENT_PATTERN = re.compile(r"^[A-Z0-9]{1,16}$")


@dataclass(frozen=True, slots=True)
class SeatCode:
    """Immutable physical seat coordinate within a venue layout (e.g. 'VIP-A-12')."""

    section: str
    row: str
    number: int

    def __post_init__(self) -> None:
        if not isinstance(self.section, str) or not _SEGMENT_PATTERN.match(self.section):
            raise ValidationError("section must be 1-16 uppercase ASCII alphanumeric characters.")
        if not isinstance(self.row, str) or not _SEGMENT_PATTERN.match(self.row):
            raise ValidationError("row must be 1-16 uppercase ASCII alphanumeric characters.")
        if not isinstance(self.number, int) or isinstance(self.number, bool):
            raise ValidationError("number must be an integer.")
        if not (1 <= self.number <= 10_000):
            raise ValidationError("number must be between 1 and 10000.")

    def __str__(self) -> str:
        return f"{self.section}-{self.row}-{self.number}"

    @classmethod
    def parse(cls, raw: str) -> SeatCode:
        """Parse canonical '<SECTION>-<ROW>-<NUMBER>' string into a SeatCode."""
        if not isinstance(raw, str):
            raise ValidationError("Seat code must be a string.")
        parts = raw.split("-")
        if len(parts) != 3:
            raise ValidationError(
                f"Invalid seat code format: {raw!r}. Expected 'SECTION-ROW-NUMBER'."
            )
        section, row, num_str = parts
        if not num_str.isascii() or not num_str.isdigit():
            raise ValidationError(f"Seat number must be a positive integer: {num_str!r}.")
        return cls(section=section, row=row, number=int(num_str))
