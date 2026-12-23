"""Explicit Composition Root wiring concrete infrastructure adapters to domain interfaces.

ARCHITECTURAL RULE:
- All dependency bindings happen exclusively here via explicit Constructor Injection.
- Dynamic Service Locator lookups (`container.resolve("...")`) are strictly prohibited.
"""

from __future__ import annotations

from dataclasses import dataclass

from django.conf import settings

from src.application.use_cases.cancel_reservation import CancelReservationUseCase
from src.application.use_cases.create_event import CreateEventWithSeatsUseCase
from src.application.use_cases.get_seat_map import GetEventSeatMapUseCase
from src.application.use_cases.list_events import GetEventDetailUseCase, ListEventsUseCase
from src.application.use_cases.list_user_reservations import ListUserReservationsUseCase
from src.application.use_cases.reserve_seat import ReserveSeatUseCase
from src.domain.events import (
    EventCreatedEvent,
    ReservationCancelledEvent,
    SeatHeldEvent,
)
from src.domain.interfaces.clock import Clock
from src.domain.interfaces.event_bus import EventBus
from src.domain.interfaces.lock_manager import LockManager
from src.domain.interfaces.repositories import (
    EventRepository,
    ReservationRepository,
    SeatRepository,
)
from src.infrastructure.cache.redis_adapters import InMemoryLockManager, RedisLockManager
from src.infrastructure.messaging.audit_observer import StructuredAuditObserver
from src.infrastructure.messaging.in_memory_event_bus import InMemoryEventBus
from src.infrastructure.persistence.repositories import (
    DjangoEventRepository,
    DjangoReservationRepository,
    DjangoSeatRepository,
)
from src.infrastructure.time.system_clock import SystemClock

# Shared process-local lock table used when USE_IN_MEMORY_LOCKS=True (tests / single-node dev).
_SHARED_IN_MEMORY_LOCK_MANAGER = InMemoryLockManager()


@dataclass(frozen=True, slots=True)
class ApplicationContainer:
    """Immutable object graph of bound ports and constructor-injected use cases."""

    event_repository: EventRepository
    seat_repository: SeatRepository
    reservation_repository: ReservationRepository
    lock_manager: LockManager
    clock: Clock
    event_bus: EventBus
    create_event_use_case: CreateEventWithSeatsUseCase
    list_events_use_case: ListEventsUseCase
    get_event_detail_use_case: GetEventDetailUseCase
    get_event_seat_map_use_case: GetEventSeatMapUseCase
    reserve_seat_use_case: ReserveSeatUseCase
    cancel_reservation_use_case: CancelReservationUseCase
    list_user_reservations_use_case: ListUserReservationsUseCase


def build_container(
    *,
    use_in_memory_locks: bool | None = None,
    redis_url: str | None = None,
    lock_ttl_seconds: int | None = None,
) -> ApplicationContainer:
    """Construct the Sprint 1 dependency graph via explicit Constructor Injection."""
    resolved_in_memory = (
        use_in_memory_locks
        if use_in_memory_locks is not None
        else bool(getattr(settings, "USE_IN_MEMORY_LOCKS", False))
    )
    resolved_redis_url = (
        redis_url if redis_url is not None else str(getattr(settings, "REDIS_URL", ""))
    )
    resolved_lock_ttl = (
        lock_ttl_seconds
        if lock_ttl_seconds is not None
        else int(getattr(settings, "SEAT_LOCK_TTL_SECONDS", 10))
    )

    event_repository: EventRepository = DjangoEventRepository()
    seat_repository: SeatRepository = DjangoSeatRepository()
    reservation_repository: ReservationRepository = DjangoReservationRepository()

    lock_manager: LockManager = (
        _SHARED_IN_MEMORY_LOCK_MANAGER
        if resolved_in_memory
        else RedisLockManager(redis_url=resolved_redis_url)
    )
    clock: Clock = SystemClock()

    event_bus: EventBus = InMemoryEventBus()
    audit_observer = StructuredAuditObserver()
    event_bus.subscribe(EventCreatedEvent, audit_observer)
    event_bus.subscribe(SeatHeldEvent, audit_observer)
    event_bus.subscribe(ReservationCancelledEvent, audit_observer)

    return ApplicationContainer(
        event_repository=event_repository,
        seat_repository=seat_repository,
        reservation_repository=reservation_repository,
        lock_manager=lock_manager,
        clock=clock,
        event_bus=event_bus,
        create_event_use_case=CreateEventWithSeatsUseCase(
            event_repository=event_repository,
            seat_repository=seat_repository,
            clock=clock,
            event_bus=event_bus,
        ),
        list_events_use_case=ListEventsUseCase(
            event_repository=event_repository,
            seat_repository=seat_repository,
        ),
        get_event_detail_use_case=GetEventDetailUseCase(
            event_repository=event_repository,
            seat_repository=seat_repository,
        ),
        get_event_seat_map_use_case=GetEventSeatMapUseCase(
            event_repository=event_repository,
            seat_repository=seat_repository,
            reservation_repository=reservation_repository,
            clock=clock,
        ),
        reserve_seat_use_case=ReserveSeatUseCase(
            event_repository=event_repository,
            seat_repository=seat_repository,
            reservation_repository=reservation_repository,
            lock_manager=lock_manager,
            clock=clock,
            event_bus=event_bus,
            lock_ttl_seconds=resolved_lock_ttl,
        ),
        cancel_reservation_use_case=CancelReservationUseCase(
            seat_repository=seat_repository,
            reservation_repository=reservation_repository,
            lock_manager=lock_manager,
            clock=clock,
            event_bus=event_bus,
            lock_ttl_seconds=resolved_lock_ttl,
        ),
        list_user_reservations_use_case=ListUserReservationsUseCase(
            reservation_repository=reservation_repository,
            seat_repository=seat_repository,
            clock=clock,
        ),
    )


def get_container() -> ApplicationContainer:
    """Return an explicitly wired ApplicationContainer using active Django settings."""
    return build_container()


def reset_in_memory_locks() -> None:
    """Clear the shared in-memory lock table (for deterministic test isolation)."""
    _SHARED_IN_MEMORY_LOCK_MANAGER.clear()
