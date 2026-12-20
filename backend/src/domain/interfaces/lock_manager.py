"""Distributed mutual-exclusion lock manager port."""

from __future__ import annotations

from abc import ABC, abstractmethod


class DistributedLockManager(ABC):
    """Port for distributed seat-hold mutual exclusion across API replicas."""

    @abstractmethod
    def acquire(self, *, resource_key: str, owner_token: str, ttl_seconds: int) -> bool:
        """Attempt non-blocking exclusive lock acquisition with bounded TTL."""

    @abstractmethod
    def release(self, *, resource_key: str, owner_token: str) -> bool:
        """Atomically release a lock only if held by `owner_token`."""
