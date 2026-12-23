"""Distributed mutual-exclusion lock manager port."""

from __future__ import annotations

from abc import ABC, abstractmethod


class LockManager(ABC):
    """ISP-compliant port for distributed mutual exclusion across API replicas."""

    @abstractmethod
    def acquire(self, key: str, ttl_seconds: int) -> str | None:
        """Attempt non-blocking exclusive lock acquisition; return owner token or None."""

    @abstractmethod
    def release(self, key: str, token: str) -> bool:
        """Atomically release lock only if currently held by `token`."""
