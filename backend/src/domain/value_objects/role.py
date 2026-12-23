"""Immutable domain role enumeration (pure Python)."""

from __future__ import annotations

from enum import StrEnum


class UserRole(StrEnum):
    """Canonical authorization roles across PulseSeat."""

    CUSTOMER = "CUSTOMER"
    ORGANIZER = "ORGANIZER"
    ADMIN = "ADMIN"
