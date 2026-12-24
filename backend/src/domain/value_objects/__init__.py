"""Immutable domain value object definitions."""

from __future__ import annotations

from src.domain.value_objects.money import Money
from src.domain.value_objects.role import UserRole
from src.domain.value_objects.seat_code import SeatCode

__all__ = ["Money", "SeatCode", "UserRole"]
