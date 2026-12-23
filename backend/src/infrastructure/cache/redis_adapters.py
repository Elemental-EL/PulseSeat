"""Redis and in-memory distributed locking adapters."""

from __future__ import annotations

import threading
import time
from typing import Any
from uuid import uuid4

import redis

from src.domain.interfaces.lock_manager import LockManager

# Atomic compare-and-delete Lua script preventing release of another worker's lock.
RELEASE_LUA_SCRIPT = """
if redis.call("get", KEYS[1]) == ARGV[1] then
    return redis.call("del", KEYS[1])
else
    return 0
end
"""


class RedisLockManager(LockManager):
    """Redis SET key token NX EX ttl + Lua compare-and-delete lock manager."""

    def __init__(self, *, redis_url: str, client: Any | None = None) -> None:
        self._redis_url = redis_url
        self._client: Any | None = client

    def _get_client(self) -> Any:
        if self._client is None:
            self._client = redis.Redis.from_url(self._redis_url, decode_responses=True)
        return self._client

    def acquire(self, key: str, ttl_seconds: int) -> str | None:
        token = uuid4().hex
        acquired = bool(self._get_client().set(key, token, nx=True, ex=ttl_seconds))
        return token if acquired else None

    def release(self, key: str, token: str) -> bool:
        result = self._get_client().eval(RELEASE_LUA_SCRIPT, 1, key, token)
        return bool(result)


class InMemoryLockManager(LockManager):
    """Thread-safe in-memory lock manager with monotonic TTL expiry for tests/local dev."""

    def __init__(self) -> None:
        self._mutex = threading.Lock()
        self._locks: dict[str, tuple[str, float]] = {}

    def acquire(self, key: str, ttl_seconds: int) -> str | None:
        now = time.monotonic()
        with self._mutex:
            existing = self._locks.get(key)
            if existing is not None:
                _, expires_at = existing
                if now < expires_at:
                    return None
                del self._locks[key]
            token = uuid4().hex
            self._locks[key] = (token, now + ttl_seconds)
            return token

    def release(self, key: str, token: str) -> bool:
        now = time.monotonic()
        with self._mutex:
            existing = self._locks.get(key)
            if existing is None:
                return False
            owner_token, expires_at = existing
            if now >= expires_at:
                del self._locks[key]
                return False
            if owner_token != token:
                return False
            del self._locks[key]
            return True

    def clear(self) -> None:
        """Reset all active locks (intended for isolated test teardown)."""
        with self._mutex:
            self._locks.clear()
