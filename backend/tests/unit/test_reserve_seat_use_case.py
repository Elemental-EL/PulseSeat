"""Pure Python unit tests for Sprint 1 application use cases (zero DB, zero Redis)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from src.application.dtos.events import CreateEventInputDTO, SeatTierSpecDTO
from src.application.dtos.reservation import CancelReservationInputDTO, ReserveSeatInputDTO
from src.application.use_cases.cancel_reservation import CancelReservationUseCase
from src.application.use_cases.create_event import CreateEventWithSeatsUseCase
from src.application.use_cases.get_seat_map import GetEventSeatMapUseCase
from src.application.use_cases.list_events import GetEventDetailUseCase, ListEventsUseCase
from src.application.use_cases.list_user_reservations import ListUserReservationsUseCase
from src.application.use_cases.reserve_seat import ReserveSeatUseCase
from src.domain.entities.event import Event, EventStatus
from src.domain.entities.reservation import Reservation, ReservationStatus
from src.domain.entities.seat import Seat
from src.domain.events import (
    DomainEvent,
    EventCreatedEvent,
    ReservationCancelledEvent,
    SeatHeldEvent,
)
from src.domain.exceptions import (
    InvalidSeatTransitionError,
    PermissionDeniedError,
    ReservationExpiredError,
    SeatAlreadyLockedError,
    SeatUnavailableError,
    ValidationError,
)
from src.domain.interfaces.clock import Clock
from src.domain.interfaces.event_bus import EventHandler
from src.domain.interfaces.repositories import (
    EventRepository,
    ReservationRepository,
    SeatAvailabilityCounts,
    SeatRepository,
)
from src.domain.states.seat_state import SeatStatus
from src.domain.value_objects.role import UserRole
from src.infrastructure.cache.redis_adapters import InMemoryLockManager
from src.infrastructure.messaging.in_memory_event_bus import InMemoryEventBus


class FakeClock(Clock):
    def __init__(self, initial: datetime) -> None:
        self._now = initial

    def now(self) -> datetime:
        return self._now

    def advance(self, delta: timedelta) -> None:
        self._now += delta


class FakeEventRepository(EventRepository):
    def __init__(self) -> None:
        self._items: dict[UUID, Event] = {}

    def get_by_id(self, event_id: UUID) -> Event | None:
        item = self._items.get(event_id)
        return deepcopy(item) if item is not None else None

    def list_published(self) -> Sequence[Event]:
        return [
            deepcopy(e)
            for e in sorted(self._items.values(), key=lambda x: (x.starts_at, x.id))
            if e.status == EventStatus.PUBLISHED
        ]

    def save(self, event: Event) -> None:
        self._items[event.id] = deepcopy(event)


class FakeSeatRepository(SeatRepository):
    def __init__(self) -> None:
        self._items: dict[UUID, Seat] = {}
        self.force_conflict_once = False

    def get_by_id(self, seat_id: UUID) -> Seat | None:
        item = self._items.get(seat_id)
        return deepcopy(item) if item is not None else None

    def list_by_event(self, event_id: UUID) -> Sequence[Seat]:
        return [deepcopy(s) for s in self._items.values() if s.event_id == event_id]

    def count_availability_by_events(
        self, event_ids: Sequence[UUID]
    ) -> Mapping[UUID, SeatAvailabilityCounts]:
        result: dict[UUID, SeatAvailabilityCounts] = {}
        for eid in event_ids:
            seats = [s for s in self._items.values() if s.event_id == eid]
            avail = sum(1 for s in seats if s.status == SeatStatus.AVAILABLE.value)
            result[eid] = SeatAvailabilityCounts(total_seats=len(seats), available_seats=avail)
        return result

    def bulk_create(self, seats: Sequence[Seat]) -> None:
        for seat in seats:
            self._items[seat.id] = deepcopy(seat)

    def save(self, seat: Seat) -> None:
        if self.force_conflict_once:
            self.force_conflict_once = False
            raise SeatUnavailableError("Simulated optimistic version conflict.")
        existing = self._items.get(seat.id)
        if existing is None or existing.version != seat.version:
            raise SeatUnavailableError("Optimistic version mismatch.")
        updated = deepcopy(seat)
        updated.version += 1
        self._items[seat.id] = updated
        seat.version += 1


class FakeReservationRepository(ReservationRepository):
    def __init__(self) -> None:
        self._items: dict[UUID, Reservation] = {}

    def get_by_id(self, reservation_id: UUID) -> Reservation | None:
        item = self._items.get(reservation_id)
        return deepcopy(item) if item is not None else None

    def list_by_user(self, user_id: int) -> Sequence[Reservation]:
        return [
            deepcopy(r)
            for r in sorted(self._items.values(), key=lambda x: x.created_at, reverse=True)
            if r.user_id == user_id
        ]

    def get_active_for_seat(self, seat_id: UUID) -> Reservation | None:
        active = [
            r
            for r in self._items.values()
            if r.seat_id == seat_id and r.status == ReservationStatus.ACTIVE
        ]
        return deepcopy(active[0]) if active else None

    def count_active_by_user_for_event(self, user_id: int, event_id: UUID, now: datetime) -> int:
        return sum(
            1
            for r in self._items.values()
            if r.user_id == user_id
            and r.event_id == event_id
            and r.status == ReservationStatus.ACTIVE
            and not r.is_expired(now)
        )

    def list_expired_active(self, now: datetime, limit: int = 100) -> list[Reservation]:
        return [
            deepcopy(r)
            for r in sorted(self._items.values(), key=lambda x: x.expires_at)
            if r.status == ReservationStatus.ACTIVE and r.is_expired(now)
        ][:limit]

    def save(self, reservation: Reservation) -> None:
        self._items[reservation.id] = deepcopy(reservation)


class RecordingObserver(EventHandler):
    def __init__(self) -> None:
        self.events: list[DomainEvent] = []

    def handle(self, event: DomainEvent) -> None:
        self.events.append(event)


class FailingObserver(EventHandler):
    def handle(self, event: DomainEvent) -> None:
        raise RuntimeError("Observer failure must not crash business transaction.")


def _make_fixture_env() -> tuple[
    FakeEventRepository,
    FakeSeatRepository,
    FakeReservationRepository,
    InMemoryLockManager,
    FakeClock,
    InMemoryEventBus,
    RecordingObserver,
]:
    now = datetime(2026, 12, 23, 12, 0, 0, tzinfo=UTC)
    event_repo = FakeEventRepository()
    seat_repo = FakeSeatRepository()
    reservation_repo = FakeReservationRepository()
    lock_manager = InMemoryLockManager()
    clock = FakeClock(now)
    event_bus = InMemoryEventBus()
    observer = RecordingObserver()
    event_bus.subscribe(DomainEvent, observer)
    return event_repo, seat_repo, reservation_repo, lock_manager, clock, event_bus, observer


def _seed_event(
    event_repo: FakeEventRepository,
    seat_repo: FakeSeatRepository,
    clock: FakeClock,
    event_bus: InMemoryEventBus,
    *,
    sale_offset: timedelta = timedelta(minutes=-5),
    status: EventStatus = EventStatus.PUBLISHED,
) -> tuple[UUID, UUID]:
    creator = CreateEventWithSeatsUseCase(
        event_repository=event_repo,
        seat_repository=seat_repo,
        clock=clock,
        event_bus=event_bus,
    )
    now = clock.now()
    summary = creator.execute(
        CreateEventInputDTO(
            organizer_id=10,
            actor_role=UserRole.ORGANIZER,
            title="Test Concert",
            description="Test desc",
            venue="Main Hall",
            starts_at=now + timedelta(days=5),
            sale_starts_at=now + sale_offset,
            tiers=(
                SeatTierSpecDTO(section="VIP", rows=("A",), seats_per_row=2, price_cents=10000),
                SeatTierSpecDTO(section="STD", rows=("B",), seats_per_row=2, price_cents=5000),
            ),
            status=status,
        )
    )
    seats = seat_repo.list_by_event(summary.id)
    return summary.id, seats[0].id


def test_create_event_role_and_duplicate_validation() -> None:
    event_repo, seat_repo, _, _, clock, event_bus, observer = _make_fixture_env()
    use_case = CreateEventWithSeatsUseCase(
        event_repository=event_repo,
        seat_repository=seat_repo,
        clock=clock,
        event_bus=event_bus,
    )
    now = clock.now()
    with pytest.raises(PermissionDeniedError):
        use_case.execute(
            CreateEventInputDTO(
                organizer_id=99,
                actor_role=UserRole.CUSTOMER,
                title="Forbidden",
                description="",
                venue="Hall",
                starts_at=now + timedelta(days=2),
                sale_starts_at=now,
                tiers=(SeatTierSpecDTO("VIP", ("A",), 2, 5000),),
            )
        )

    with pytest.raises(ValidationError, match="Duplicate seat code"):
        use_case.execute(
            CreateEventInputDTO(
                organizer_id=10,
                actor_role=UserRole.ADMIN,
                title="Dupes",
                description="",
                venue="Hall",
                starts_at=now + timedelta(days=2),
                sale_starts_at=now,
                tiers=(
                    SeatTierSpecDTO("VIP", ("A",), 2, 5000),
                    SeatTierSpecDTO("VIP", ("A",), 1, 7000),
                ),
            )
        )

    summary = use_case.execute(
        CreateEventInputDTO(
            organizer_id=10,
            actor_role=UserRole.ORGANIZER,
            title="Valid Event",
            description="Great show",
            venue="Arena",
            starts_at=now + timedelta(days=2),
            sale_starts_at=now,
            tiers=(SeatTierSpecDTO("VIP", ("A",), 3, 12000),),
        )
    )
    assert summary.total_seats == 3
    assert summary.available_seats == 3
    assert any(isinstance(ev, EventCreatedEvent) for ev in observer.events)


def test_list_events_and_sorted_seat_map() -> None:
    event_repo, seat_repo, res_repo, _, clock, event_bus, _ = _make_fixture_env()
    event_id, _ = _seed_event(event_repo, seat_repo, clock, event_bus)

    events = ListEventsUseCase(event_repository=event_repo, seat_repository=seat_repo).execute()
    assert len(events) == 1
    assert events[0].total_seats == 4
    assert events[0].available_seats == 4

    detail = GetEventDetailUseCase(event_repository=event_repo, seat_repository=seat_repo).execute(
        event_id
    )
    assert detail.id == event_id

    seat_map = GetEventSeatMapUseCase(
        event_repository=event_repo,
        seat_repository=seat_repo,
        reservation_repository=res_repo,
        clock=clock,
    ).execute(event_id)
    assert [s.code for s in seat_map.seats] == ["STD-B-1", "STD-B-2", "VIP-A-1", "VIP-A-2"]


def test_reserve_seat_happy_path_double_book_and_observer_isolation() -> None:
    event_repo, seat_repo, res_repo, lock_mgr, clock, event_bus, observer = _make_fixture_env()
    event_bus.subscribe(SeatHeldEvent, FailingObserver())
    event_id, seat_id = _seed_event(event_repo, seat_repo, clock, event_bus)

    reserve_uc = ReserveSeatUseCase(
        event_repository=event_repo,
        seat_repository=seat_repo,
        reservation_repository=res_repo,
        lock_manager=lock_mgr,
        clock=clock,
        event_bus=event_bus,
    )
    res = reserve_uc.execute(ReserveSeatInputDTO(event_id=event_id, seat_id=seat_id, user_id=1))
    assert res.status == "ACTIVE"
    assert res.expires_at == clock.now() + timedelta(seconds=600)
    assert any(isinstance(ev, SeatHeldEvent) for ev in observer.events)

    # Lock must be released after execution.
    probe_token = lock_mgr.acquire(f"lock:seat:{event_id}:{seat_id}", 5)
    assert probe_token is not None
    assert lock_mgr.release(f"lock:seat:{event_id}:{seat_id}", probe_token) is True

    # Double booking fails via SeatState machine.
    with pytest.raises(InvalidSeatTransitionError):
        reserve_uc.execute(ReserveSeatInputDTO(event_id=event_id, seat_id=seat_id, user_id=2))


def test_reserve_seat_lock_contention_and_optimistic_conflict() -> None:
    event_repo, seat_repo, res_repo, lock_mgr, clock, event_bus, _ = _make_fixture_env()
    event_id, seat_id = _seed_event(event_repo, seat_repo, clock, event_bus)

    reserve_uc = ReserveSeatUseCase(
        event_repository=event_repo,
        seat_repository=seat_repo,
        reservation_repository=res_repo,
        lock_manager=lock_mgr,
        clock=clock,
        event_bus=event_bus,
    )
    lock_key = f"lock:seat:{event_id}:{seat_id}"
    held_token = lock_mgr.acquire(lock_key, 30)
    assert held_token is not None
    with pytest.raises(SeatAlreadyLockedError):
        reserve_uc.execute(ReserveSeatInputDTO(event_id=event_id, seat_id=seat_id, user_id=1))
    assert lock_mgr.release(lock_key, held_token) is True

    seat_repo.force_conflict_once = True
    with pytest.raises(SeatUnavailableError):
        reserve_uc.execute(ReserveSeatInputDTO(event_id=event_id, seat_id=seat_id, user_id=1))


def test_reserve_seat_rejects_sale_not_started() -> None:
    event_repo, seat_repo, res_repo, lock_mgr, clock, event_bus, _ = _make_fixture_env()
    event_id, seat_id = _seed_event(
        event_repo, seat_repo, clock, event_bus, sale_offset=timedelta(hours=2)
    )
    reserve_uc = ReserveSeatUseCase(
        event_repository=event_repo,
        seat_repository=seat_repo,
        reservation_repository=res_repo,
        lock_manager=lock_mgr,
        clock=clock,
        event_bus=event_bus,
    )
    with pytest.raises(SeatUnavailableError, match="not started"):
        reserve_uc.execute(ReserveSeatInputDTO(event_id=event_id, seat_id=seat_id, user_id=1))


def test_expired_hold_reclamation_and_user_listing() -> None:
    event_repo, seat_repo, res_repo, lock_mgr, clock, event_bus, _ = _make_fixture_env()
    event_id, seat_id = _seed_event(event_repo, seat_repo, clock, event_bus)

    reserve_uc = ReserveSeatUseCase(
        event_repository=event_repo,
        seat_repository=seat_repo,
        reservation_repository=res_repo,
        lock_manager=lock_mgr,
        clock=clock,
        event_bus=event_bus,
    )
    first = reserve_uc.execute(
        ReserveSeatInputDTO(event_id=event_id, seat_id=seat_id, user_id=1, hold_ttl_seconds=60)
    )
    clock.advance(timedelta(seconds=61))

    second = reserve_uc.execute(
        ReserveSeatInputDTO(event_id=event_id, seat_id=seat_id, user_id=2, hold_ttl_seconds=600)
    )
    assert second.user_id == 2
    assert second.status == "ACTIVE"
    old_res = res_repo.get_by_id(first.id)
    assert old_res is not None
    assert old_res.status == ReservationStatus.EXPIRED

    # Advance past second hold expiry and confirm ListUserReservationsUseCase marks it EXPIRED.
    clock.advance(timedelta(seconds=601))
    listed = ListUserReservationsUseCase(
        reservation_repository=res_repo, seat_repository=seat_repo, clock=clock
    ).execute(user_id=2)
    assert listed[0].status == "EXPIRED"


def test_cancel_reservation_ownership_and_expiry() -> None:
    event_repo, seat_repo, res_repo, lock_mgr, clock, event_bus, observer = _make_fixture_env()
    event_id, seat_id = _seed_event(event_repo, seat_repo, clock, event_bus)

    reserve_uc = ReserveSeatUseCase(
        event_repository=event_repo,
        seat_repository=seat_repo,
        reservation_repository=res_repo,
        lock_manager=lock_mgr,
        clock=clock,
        event_bus=event_bus,
    )
    cancel_uc = CancelReservationUseCase(
        seat_repository=seat_repo,
        reservation_repository=res_repo,
        lock_manager=lock_mgr,
        clock=clock,
        event_bus=event_bus,
    )

    res = reserve_uc.execute(
        ReserveSeatInputDTO(event_id=event_id, seat_id=seat_id, user_id=1, hold_ttl_seconds=300)
    )
    with pytest.raises(PermissionDeniedError):
        cancel_uc.execute(
            CancelReservationInputDTO(
                reservation_id=res.id, actor_user_id=2, actor_role=UserRole.CUSTOMER
            )
        )

    cancelled = cancel_uc.execute(
        CancelReservationInputDTO(
            reservation_id=res.id, actor_user_id=1, actor_role=UserRole.CUSTOMER
        )
    )
    assert cancelled.status == "CANCELLED"
    seat = seat_repo.get_by_id(seat_id)
    assert seat is not None
    assert seat.status == "AVAILABLE"
    assert any(isinstance(ev, ReservationCancelledEvent) for ev in observer.events)

    # Admin can cancel a new active hold, and expired holds raise ReservationExpiredError.
    res2 = reserve_uc.execute(
        ReserveSeatInputDTO(event_id=event_id, seat_id=seat_id, user_id=2, hold_ttl_seconds=60)
    )
    clock.advance(timedelta(seconds=61))
    with pytest.raises(ReservationExpiredError):
        cancel_uc.execute(
            CancelReservationInputDTO(
                reservation_id=res2.id, actor_user_id=999, actor_role=UserRole.ADMIN
            )
        )
