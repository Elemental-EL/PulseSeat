"""SeatCode value object stub."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SeatCode:
    """Immutable physical seat coordinate within a venue layout."""

    section: str
    row: str
    number: int
