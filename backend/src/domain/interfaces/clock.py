"""Clock port enabling deterministic time control in domain/application tests."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime


class Clock(ABC):
    """Abstract wall-clock provider returning timezone-aware UTC timestamps."""

    @abstractmethod
    def now(self) -> datetime:
        """Return the current timezone-aware UTC datetime."""
