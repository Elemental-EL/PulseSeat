"""Explicit Composition Root wiring concrete infrastructure adapters to domain interfaces.

ARCHITECTURAL RULE:
- All dependency bindings happen exclusively here via explicit Constructor Injection.
- Dynamic Service Locator lookups (`container.resolve("...")`) are strictly prohibited.
"""

from __future__ import annotations

from dataclasses import dataclass

from django.conf import settings

from src.application.use_cases.cancel_reservation import CancelReservationUseCase
from src.application.use_cases.checkout_reservation import CheckoutReservationUseCase
from src.application.use_cases.create_event import CreateEventWithSeatsUseCase
from src.application.use_cases.expire_reservations import ExpireStaleReservationsUseCase
from src.application.use_cases.get_seat_map import GetEventSeatMapUseCase
from src.application.use_cases.list_events import GetEventDetailUseCase, ListEventsUseCase
from src.application.use_cases.list_user_reservations import ListUserReservationsUseCase
from src.application.use_cases.orders import GetOrderDetailUseCase, ListUserOrdersUseCase
from src.application.use_cases.organizer_analytics import GetOrganizerAnalyticsUseCase
from src.application.use_cases.refund_order import RefundOrderUseCase
from src.application.use_cases.reserve_seat import ReserveSeatUseCase
from src.domain.events import (
    DomainEvent,
    OrderPaidEvent,
    OrderRefundedEvent,
)
from src.domain.interfaces.clock import Clock
from src.domain.interfaces.event_bus import EventBus
from src.domain.interfaces.lock_manager import LockManager
from src.domain.interfaces.payment_gateway import PaymentGatewayResolver
from src.domain.interfaces.repositories import (
    AuditWriter,
    EventRepository,
    IdempotencyStore,
    OrderRepository,
    ReservationRepository,
    SeatRepository,
)
from src.infrastructure.cache.redis_adapters import InMemoryLockManager, RedisLockManager
from src.infrastructure.cache.seat_cache_proxy import (
    CachedSeatRepositoryProxy,
    InMemoryKeyValueCache,
    KeyValueCacheClient,
    RedisKeyValueCache,
)
from src.infrastructure.messaging.audit_observer import StructuredAuditObserver
from src.infrastructure.messaging.in_memory_event_bus import InMemoryEventBus
from src.infrastructure.messaging.observers import (
    CeleryNotificationObserver,
    MetricsObserver,
    PersistentAuditObserver,
)
from src.infrastructure.payments.factory import PaymentGatewayFactory
from src.infrastructure.persistence.repositories import (
    DjangoAuditWriter,
    DjangoEventRepository,
    DjangoIdempotencyStore,
    DjangoOrderRepository,
    DjangoReservationRepository,
    DjangoSeatRepository,
)
from src.infrastructure.time.system_clock import SystemClock

# Shared process-local state used when USE_IN_MEMORY_LOCKS=True (tests / single-node dev).
_SHARED_IN_MEMORY_LOCK_MANAGER = InMemoryLockManager()
_SHARED_IN_MEMORY_CACHE = InMemoryKeyValueCache()


@dataclass(frozen=True, slots=True)
class ApplicationContainer:
    """Immutable object graph of bound ports and constructor-injected use cases."""

    event_repository: EventRepository
    seat_repository: SeatRepository
    reservation_repository: ReservationRepository
    order_repository: OrderRepository
    idempotency_store: IdempotencyStore
    audit_writer: AuditWriter
    payment_gateway_resolver: PaymentGatewayResolver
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
    checkout_reservation_use_case: CheckoutReservationUseCase
    refund_order_use_case: RefundOrderUseCase
    list_user_orders_use_case: ListUserOrdersUseCase
    get_order_detail_use_case: GetOrderDetailUseCase
    get_organizer_analytics_use_case: GetOrganizerAnalyticsUseCase
    expire_stale_reservations_use_case: ExpireStaleReservationsUseCase


def build_container(
    *,
    use_in_memory_locks: bool | None = None,
    redis_url: str | None = None,
    lock_ttl_seconds: int | None = None,
    max_active_holds_per_event: int | None = None,
    seat_map_cache_ttl_seconds: int | None = None,
) -> ApplicationContainer:
    """Construct the Sprint 1 & 2 dependency graph via explicit Constructor Injection."""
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
    resolved_max_holds = (
        max_active_holds_per_event
        if max_active_holds_per_event is not None
        else int(getattr(settings, "MAX_ACTIVE_HOLDS_PER_EVENT", 4))
    )
    resolved_cache_ttl = (
        seat_map_cache_ttl_seconds
        if seat_map_cache_ttl_seconds is not None
        else int(getattr(settings, "SEAT_MAP_CACHE_TTL_SECONDS", 30))
    )

    cache_client: KeyValueCacheClient = (
        _SHARED_IN_MEMORY_CACHE
        if resolved_in_memory
        else RedisKeyValueCache(redis_url=resolved_redis_url)
    )

    event_repository: EventRepository = DjangoEventRepository()
    raw_seat_repository: SeatRepository = DjangoSeatRepository()
    seat_repository: SeatRepository = CachedSeatRepositoryProxy(
        inner=raw_seat_repository,
        cache_client=cache_client,
        ttl_seconds=resolved_cache_ttl,
    )
    reservation_repository: ReservationRepository = DjangoReservationRepository()
    order_repository: OrderRepository = DjangoOrderRepository()
    idempotency_store: IdempotencyStore = DjangoIdempotencyStore()
    audit_writer: AuditWriter = DjangoAuditWriter()
    payment_gateway_resolver: PaymentGatewayResolver = PaymentGatewayFactory()

    lock_manager: LockManager = (
        _SHARED_IN_MEMORY_LOCK_MANAGER
        if resolved_in_memory
        else RedisLockManager(redis_url=resolved_redis_url)
    )
    clock: Clock = SystemClock()

    event_bus: EventBus = InMemoryEventBus()
    event_bus.subscribe(DomainEvent, StructuredAuditObserver())
    event_bus.subscribe(DomainEvent, PersistentAuditObserver(audit_writer=audit_writer))
    event_bus.subscribe(DomainEvent, MetricsObserver())

    notification_observer = CeleryNotificationObserver()
    event_bus.subscribe(OrderPaidEvent, notification_observer)
    event_bus.subscribe(OrderRefundedEvent, notification_observer)

    return ApplicationContainer(
        event_repository=event_repository,
        seat_repository=seat_repository,
        reservation_repository=reservation_repository,
        order_repository=order_repository,
        idempotency_store=idempotency_store,
        audit_writer=audit_writer,
        payment_gateway_resolver=payment_gateway_resolver,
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
            max_active_holds_per_event=resolved_max_holds,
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
        checkout_reservation_use_case=CheckoutReservationUseCase(
            reservation_repository=reservation_repository,
            seat_repository=seat_repository,
            event_repository=event_repository,
            order_repository=order_repository,
            idempotency_store=idempotency_store,
            payment_gateway_resolver=payment_gateway_resolver,
            lock_manager=lock_manager,
            clock=clock,
            event_bus=event_bus,
            lock_ttl_seconds=max(resolved_lock_ttl, 15),
        ),
        refund_order_use_case=RefundOrderUseCase(
            order_repository=order_repository,
            seat_repository=seat_repository,
            payment_gateway_resolver=payment_gateway_resolver,
            lock_manager=lock_manager,
            clock=clock,
            event_bus=event_bus,
            lock_ttl_seconds=max(resolved_lock_ttl, 15),
        ),
        list_user_orders_use_case=ListUserOrdersUseCase(
            order_repository=order_repository,
        ),
        get_order_detail_use_case=GetOrderDetailUseCase(
            order_repository=order_repository,
        ),
        get_organizer_analytics_use_case=GetOrganizerAnalyticsUseCase(
            event_repository=event_repository,
            seat_repository=seat_repository,
            order_repository=order_repository,
        ),
        expire_stale_reservations_use_case=ExpireStaleReservationsUseCase(
            reservation_repository=reservation_repository,
            seat_repository=seat_repository,
            lock_manager=lock_manager,
            clock=clock,
            event_bus=event_bus,
            lock_ttl_seconds=resolved_lock_ttl,
        ),
    )


def get_container() -> ApplicationContainer:
    """Return an explicitly wired ApplicationContainer using active Django settings."""
    return build_container()


def reset_in_memory_locks() -> None:
    """Clear shared in-memory lock and seat-map cache tables for isolated tests."""
    _SHARED_IN_MEMORY_LOCK_MANAGER.clear()
    _SHARED_IN_MEMORY_CACHE.clear()
