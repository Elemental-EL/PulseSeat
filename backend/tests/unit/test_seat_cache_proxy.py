"""Unit tests for the GoF CachedSeatRepositoryProxy caching and invalidation behavior."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from uuid import UUID, uuid4

from src.domain.entities.seat import Seat
from src.domain.interfaces.repositories import SeatAvailabilityCounts, SeatRepository
from src.domain.value_objects.money import Money
from src.domain.value_objects.seat_code import SeatCode
from src.infrastructure.cache.seat_cache_proxy import (
    CachedSeatRepositoryProxy,
    InMemoryKeyValueCache,
)
from src.infrastructure.observability.metrics import SEAT_MAP_CACHE_TOTAL


class CountingSeatRepository(SeatRepository):
    def __init__(self, seats: list[Seat]) -> None:
        self._seats = {s.id: s for s in seats}
        self.list_calls = 0

    def get_by_id(self, seat_id: UUID) -> Seat | None:
        return self._seats.get(seat_id)

    def list_by_event(self, event_id: UUID) -> Sequence[Seat]:
        self.list_calls += 1
        return [s for s in self._seats.values() if s.event_id == event_id]

    def count_availability_by_events(
        self, event_ids: Sequence[UUID]
    ) -> Mapping[UUID, SeatAvailabilityCounts]:
        return {}

    def bulk_create(self, seats: Sequence[Seat]) -> None:
        for seat in seats:
            self._seats[seat.id] = seat

    def save(self, seat: Seat) -> None:
        self._seats[seat.id] = seat


class BrokenCacheClient:
    def get(self, key: str) -> str | None:
        raise RuntimeError("Redis unavailable")

    def setex(self, key: str, ttl_seconds: int, value: str) -> None:
        raise RuntimeError("Redis unavailable")

    def delete(self, key: str) -> None:
        raise RuntimeError("Redis unavailable")


def _cache_counter(result: str) -> float:
    return float(SEAT_MAP_CACHE_TOTAL.labels(result=result)._value.get())


def test_proxy_caches_hits_and_invalidates_on_write() -> None:
    event_id = uuid4()
    seat = Seat(
        id=uuid4(),
        event_id=event_id,
        code=SeatCode("VIP", "A", 1),
        price=Money(10000, "USD"),
    )
    inner = CountingSeatRepository([seat])
    cache = InMemoryKeyValueCache()
    proxy = CachedSeatRepositoryProxy(inner=inner, cache_client=cache, ttl_seconds=30)

    before_miss = _cache_counter("miss")
    before_hit = _cache_counter("hit")
    before_inv = _cache_counter("invalidation")

    first = proxy.list_by_event(event_id)
    assert len(first) == 1
    assert inner.list_calls == 1
    assert _cache_counter("miss") == before_miss + 1.0

    # Second read served strictly from cache without hitting inner repository.
    second = proxy.list_by_event(event_id)
    assert len(second) == 1
    assert inner.list_calls == 1
    assert _cache_counter("hit") == before_hit + 1.0

    # Saving invalidates cache so next read fetches updated seat state.
    seat.hold()
    proxy.save(seat)
    assert _cache_counter("invalidation") == before_inv + 1.0

    third = proxy.list_by_event(event_id)
    assert inner.list_calls == 2
    assert third[0].status == "HELD"

    # bulk_create also invalidates cache.
    new_seat = Seat(
        id=uuid4(),
        event_id=event_id,
        code=SeatCode("VIP", "A", 2),
        price=Money(10000, "USD"),
    )
    proxy.bulk_create([new_seat])
    fourth = proxy.list_by_event(event_id)
    assert inner.list_calls == 3
    assert len(fourth) == 2


def test_proxy_degrades_gracefully_when_cache_raises() -> None:
    event_id = uuid4()
    seat = Seat(
        id=uuid4(),
        event_id=event_id,
        code=SeatCode("STD", "B", 1),
        price=Money(5000, "USD"),
    )
    inner = CountingSeatRepository([seat])
    proxy = CachedSeatRepositoryProxy(inner=inner, cache_client=BrokenCacheClient(), ttl_seconds=30)

    result = proxy.list_by_event(event_id)
    assert len(result) == 1
    assert inner.list_calls == 1

    seat.hold()
    proxy.save(seat)
    assert inner.get_by_id(seat.id) is not None
