"""GoF Caching Proxy for SeatRepository with immediate invalidation and graceful fallback."""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Mapping, Sequence
from typing import Any, Protocol
from uuid import UUID

import redis
import structlog

from src.domain.entities.seat import Seat
from src.domain.interfaces.repositories import SeatAvailabilityCounts, SeatRepository
from src.domain.states.seat_state import state_from_name
from src.domain.value_objects.money import Money
from src.domain.value_objects.seat_code import SeatCode
from src.infrastructure.observability.metrics import SEAT_MAP_CACHE_TOTAL

logger = structlog.get_logger("pulseseat.cache")


class KeyValueCacheClient(Protocol):
    """Minimal cache protocol implemented by Redis and in-memory backends."""

    def get(self, key: str) -> str | None: ...

    def setex(self, key: str, ttl_seconds: int, value: str) -> None: ...

    def delete(self, key: str) -> None: ...


class InMemoryKeyValueCache:
    """Thread-safe TTL key-value cache for tests and single-process local runs."""

    def __init__(self) -> None:
        self._mutex = threading.Lock()
        self._store: dict[str, tuple[str, float]] = {}

    def get(self, key: str) -> str | None:
        now = time.monotonic()
        with self._mutex:
            entry = self._store.get(key)
            if entry is None:
                return None
            value, expires_at = entry
            if now >= expires_at:
                del self._store[key]
                return None
            return value

    def setex(self, key: str, ttl_seconds: int, value: str) -> None:
        with self._mutex:
            self._store[key] = (value, time.monotonic() + ttl_seconds)

    def delete(self, key: str) -> None:
        with self._mutex:
            self._store.pop(key, None)

    def clear(self) -> None:
        with self._mutex:
            self._store.clear()


class RedisKeyValueCache:
    """Thin Redis-backed adapter implementing KeyValueCacheClient."""

    def __init__(self, *, redis_url: str, client: Any | None = None) -> None:
        self._redis_url = redis_url
        self._client: Any | None = client

    def _get_client(self) -> Any:
        if self._client is None:
            self._client = redis.Redis.from_url(self._redis_url, decode_responses=True)
        return self._client

    def get(self, key: str) -> str | None:
        result = self._get_client().get(key)
        return str(result) if result is not None else None

    def setex(self, key: str, ttl_seconds: int, value: str) -> None:
        self._get_client().setex(key, ttl_seconds, value)

    def delete(self, key: str) -> None:
        self._get_client().delete(key)


def _seat_cache_key(event_id: UUID) -> str:
    return f"seatmap:v1:{event_id}"


def _serialize_seats(seats: Sequence[Seat]) -> str:
    return json.dumps(
        [
            {
                "id": str(seat.id),
                "event_id": str(seat.event_id),
                "section": seat.code.section,
                "row": seat.code.row,
                "number": seat.code.number,
                "price_cents": seat.price.amount_cents,
                "currency": seat.price.currency,
                "status": seat.state.name,
                "version": seat.version,
            }
            for seat in seats
        ]
    )


def _deserialize_seats(raw_json: str) -> list[Seat]:
    items = json.loads(raw_json)
    return [
        Seat(
            id=UUID(item["id"]),
            event_id=UUID(item["event_id"]),
            code=SeatCode(
                section=item["section"],
                row=item["row"],
                number=int(item["number"]),
            ),
            price=Money(amount_cents=int(item["price_cents"]), currency=item["currency"]),
            state=state_from_name(item["status"]),
            version=int(item["version"]),
        )
        for item in items
    ]


class CachedSeatRepositoryProxy(SeatRepository):
    """GoF Proxy caching `list_by_event` seat maps with write-through invalidation."""

    def __init__(
        self,
        *,
        inner: SeatRepository,
        cache_client: KeyValueCacheClient,
        ttl_seconds: int = 30,
    ) -> None:
        self._inner = inner
        self._cache_client = cache_client
        self._ttl_seconds = ttl_seconds

    def get_by_id(self, seat_id: UUID) -> Seat | None:
        return self._inner.get_by_id(seat_id)

    def list_by_event(self, event_id: UUID) -> Sequence[Seat]:
        key = _seat_cache_key(event_id)
        cache_read_ok = True
        try:
            cached = self._cache_client.get(key)
        except Exception:
            cache_read_ok = False
            cached = None
            logger.warning("seat_map_cache_read_failed", event_id=str(event_id), exc_info=True)

        if cached is not None:
            try:
                seats = _deserialize_seats(cached)
            except Exception:
                logger.warning(
                    "seat_map_cache_corrupt_payload", event_id=str(event_id), exc_info=True
                )
            else:
                SEAT_MAP_CACHE_TOTAL.labels(result="hit").inc()
                return seats

        if cache_read_ok:
            SEAT_MAP_CACHE_TOTAL.labels(result="miss").inc()

        seats = list(self._inner.list_by_event(event_id))
        try:
            self._cache_client.setex(key, self._ttl_seconds, _serialize_seats(seats))
        except Exception:
            logger.warning("seat_map_cache_write_failed", event_id=str(event_id), exc_info=True)
        return seats

    def count_availability_by_events(
        self, event_ids: Sequence[UUID]
    ) -> Mapping[UUID, SeatAvailabilityCounts]:
        return self._inner.count_availability_by_events(event_ids)

    def bulk_create(self, seats: Sequence[Seat]) -> None:
        self._inner.bulk_create(seats)
        for event_id in {seat.event_id for seat in seats}:
            self._invalidate(event_id)

    def save(self, seat: Seat) -> None:
        self._inner.save(seat)
        self._invalidate(seat.event_id)

    def _invalidate(self, event_id: UUID) -> None:
        try:
            self._cache_client.delete(_seat_cache_key(event_id))
            SEAT_MAP_CACHE_TOTAL.labels(result="invalidation").inc()
        except Exception:
            logger.warning(
                "seat_map_cache_invalidation_failed", event_id=str(event_id), exc_info=True
            )
