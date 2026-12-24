"""System UTC wall-clock implementation of the domain Clock port."""

from __future__ import annotations

from datetime import UTC, datetime

from src.domain.interfaces.clock import Clock


class SystemClock(Clock):
    """Production clock returning current timezone-aware UTC datetime."""

    def now(self) -> datetime:
        return datetime.now(UTC)
