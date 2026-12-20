"""Explicit Composition Root wiring concrete infrastructure adapters to domain interfaces.

ARCHITECTURAL RULE:
- All dependency bindings happen exclusively here via explicit Constructor Injection.
- Dynamic Service Locator lookups (`container.resolve("...")`) are strictly prohibited.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from django.conf import settings

from src.application.use_cases.reserve_seat import ReserveSeatUseCase
from src.domain.interfaces.event_bus import DomainEventSubscriber, EventBus
from src.domain.interfaces.lock_manager import DistributedLockManager
from src.domain.interfaces.payment_gateway import PaymentGateway
from src.domain.interfaces.repositories import (
    EventRepository,
    OrderRepository,
    ReservationRepository,
    SeatRepository,
)
from src.infrastructure.cache.redis_adapters import (
    CachingSeatRepositoryProxy,
    RedisDistributedLockManager,
)
from src.infrastructure.messaging.celery_event_bus import CeleryEventBus
from src.infrastructure.payments.gateways import PaymentGatewayFactory
from src.infrastructure.persistence.repositories import (
    DjangoEventRepository,
    DjangoOrderRepository,
    DjangoReservationRepository,
    DjangoSeatRepository,
)


@dataclass(frozen=True, slots=True)
class ApplicationContainer:
    """Immutable object graph of bound ports and constructor-injected use cases."""

    event_repository: EventRepository
    seat_repository: SeatRepository
    reservation_repository: ReservationRepository
    order_repository: OrderRepository
    lock_manager: DistributedLockManager
    payment_gateway: PaymentGateway
    event_bus: EventBus
    reserve_seat_use_case: ReserveSeatUseCase


def build_container(
    *,
    redis_url: str | None = None,
    payment_provider: str | None = None,
    event_subscribers: Sequence[DomainEventSubscriber] = (),
) -> ApplicationContainer:
    """Construct the application dependency graph via explicit Constructor Injection."""
    resolved_redis_url: str = (
        redis_url if redis_url is not None else str(getattr(settings, "REDIS_URL", ""))
    )
    resolved_payment_provider: str = (
        payment_provider
        if payment_provider is not None
        else str(getattr(settings, "PAYMENT_GATEWAY_PROVIDER", "modern_stripe"))
    )

    event_repository: EventRepository = DjangoEventRepository()
    raw_seat_repository: SeatRepository = DjangoSeatRepository()
    seat_repository: SeatRepository = CachingSeatRepositoryProxy(
        inner=raw_seat_repository,
        redis_url=resolved_redis_url,
    )
    reservation_repository: ReservationRepository = DjangoReservationRepository()
    order_repository: OrderRepository = DjangoOrderRepository()

    lock_manager: DistributedLockManager = RedisDistributedLockManager(
        redis_url=resolved_redis_url,
    )
    payment_gateway: PaymentGateway = PaymentGatewayFactory.create(resolved_payment_provider)
    event_bus: EventBus = CeleryEventBus(subscribers=event_subscribers)

    reserve_seat_use_case = ReserveSeatUseCase(
        seat_repository=seat_repository,
        reservation_repository=reservation_repository,
        lock_manager=lock_manager,
        event_bus=event_bus,
    )

    return ApplicationContainer(
        event_repository=event_repository,
        seat_repository=seat_repository,
        reservation_repository=reservation_repository,
        order_repository=order_repository,
        lock_manager=lock_manager,
        payment_gateway=payment_gateway,
        event_bus=event_bus,
        reserve_seat_use_case=reserve_seat_use_case,
    )
