"""Redis lock manager and GoF Caching Proxy repository adapter stubs."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from src.domain.entities.seat import Seat
from src.domain.interfaces.lock_manager import DistributedLockManager
from src.domain.interfaces.repositories import SeatRepository


class RedisDistributedLockManager(DistributedLockManager):
    """Redis SET NX EX + Lua compare-and-delete lock manager adapter stub."""

    def __init__(self, *, redis_url: str) -> None:
        self._redis_url = redis_url

    def acquire(self, *, resource_key: str, owner_token: str, ttl_seconds: int) -> bool:
        raise NotImplementedError(
            f"RedisDistributedLockManager.acquire stub ({resource_key}, ttl={ttl_seconds})."
        )

    def release(self, *, resource_key: str, owner_token: str) -> bool:
        raise NotImplementedError(f"RedisDistributedLockManager.release stub ({resource_key}).")


class CachingSeatRepositoryProxy(SeatRepository):
    """GoF Proxy wrapping an inner SeatRepository with Redis read-through caching."""

    def __init__(self, *, inner: SeatRepository, redis_url: str) -> None:
        self._inner = inner
        self._redis_url = redis_url

    def get_by_id(self, event_id: UUID, seat_id: UUID) -> Seat | None:
        return self._inner.get_by_id(event_id, seat_id)

    def list_by_event(self, event_id: UUID) -> Sequence[Seat]:
        return self._inner.list_by_event(event_id)

    def save(self, seat: Seat) -> None:
        self._inner.save(seat)
