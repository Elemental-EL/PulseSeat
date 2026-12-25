"""Pure Python unit tests for Order, TicketCode, Checkout, Refund, Analytics, and Expiry."""

from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from src.application.dtos.orders import CheckoutRequestDTO, RefundOrderInputDTO
from src.application.dtos.reservation import ReserveSeatInputDTO
from src.application.use_cases.checkout_reservation import CheckoutReservationUseCase
from src.application.use_cases.expire_reservations import ExpireStaleReservationsUseCase
from src.application.use_cases.orders import GetOrderDetailUseCase, ListUserOrdersUseCase
from src.application.use_cases.organizer_analytics import GetOrganizerAnalyticsUseCase
from src.application.use_cases.refund_order import RefundOrderUseCase
from src.application.use_cases.reserve_seat import ReserveSeatUseCase
from src.domain.entities.event import Event, EventStatus
from src.domain.entities.order import Order, OrderStatus
from src.domain.entities.reservation import ReservationStatus
from src.domain.entities.seat import Seat
from src.domain.events import (
    DomainEvent,
    OrderFailedEvent,
    OrderPaidEvent,
    OrderRefundedEvent,
    ReservationExpiredEvent,
)
from src.domain.exceptions import (
    IdempotencyConflictError,
    InvalidOrderTransitionError,
    PaymentFailedError,
    PermissionDeniedError,
    ReservationExpiredError,
    ReservationLimitExceededError,
    ValidationError,
)
from src.domain.interfaces.payment_gateway import PaymentGateway, PaymentGatewayResolver
from src.domain.interfaces.repositories import (
    IdempotencyRecord,
    IdempotencyStore,
    OrderRepository,
)
from src.domain.value_objects.money import Money
from src.domain.value_objects.payment import PaymentProvider, PaymentResult
from src.domain.value_objects.role import UserRole
from src.domain.value_objects.seat_code import SeatCode
from src.domain.value_objects.ticket_code import TicketCode
from src.infrastructure.cache.redis_adapters import InMemoryLockManager
from src.infrastructure.messaging.in_memory_event_bus import InMemoryEventBus
from tests.unit.test_reserve_seat_use_case import (
    FakeClock,
    FakeEventRepository,
    FakeReservationRepository,
    FakeSeatRepository,
    RecordingObserver,
)


class FakeOrderRepository(OrderRepository):
    def __init__(self) -> None:
        self._items: dict[UUID, Order] = {}

    def get_by_id(self, order_id: UUID) -> Order | None:
        item = self._items.get(order_id)
        return deepcopy(item) if item is not None else None

    def get_by_idempotency_key(self, idempotency_key: str, user_id: int) -> Order | None:
        matches = [
            o
            for o in self._items.values()
            if o.user_id == user_id and o.idempotency_key == idempotency_key
        ]
        if not matches:
            return None
        matches.sort(key=lambda o: o.created_at, reverse=True)
        return deepcopy(matches[0])

    def list_by_user(self, user_id: int) -> list[Order]:
        return [
            deepcopy(o)
            for o in sorted(self._items.values(), key=lambda x: x.created_at, reverse=True)
            if o.user_id == user_id
        ]

    def list_by_event(self, event_id: UUID) -> list[Order]:
        return [
            deepcopy(o)
            for o in sorted(self._items.values(), key=lambda x: x.created_at, reverse=True)
            if o.event_id == event_id
        ]

    def save(self, order: Order) -> None:
        self._items[order.id] = deepcopy(order)


class FakeIdempotencyStore(IdempotencyStore):
    def __init__(self) -> None:
        self._items: dict[tuple[int, str], IdempotencyRecord] = {}

    def get(self, key: str, user_id: int) -> IdempotencyRecord | None:
        return self._items.get((user_id, key))

    def save(self, record: IdempotencyRecord) -> None:
        self._items[(record.user_id, record.key)] = record


class FakePaymentGateway(PaymentGateway):
    def __init__(self, provider: PaymentProvider, *, should_succeed: bool = True) -> None:
        self._provider = provider
        self.should_succeed = should_succeed
        self.charge_calls = 0
        self.refund_calls = 0

    def charge(self, amount: Money, reference_id: str, metadata: dict[str, str]) -> PaymentResult:
        self.charge_calls += 1
        if not self.should_succeed:
            return PaymentResult(
                success=False,
                provider=self._provider,
                transaction_id="",
                failure_reason="Declined in fake gateway.",
            )
        return PaymentResult(
            success=True,
            provider=self._provider,
            transaction_id=f"TX-{self._provider.value.upper()}-{self.charge_calls}",
        )

    def refund(self, transaction_id: str, amount: Money) -> PaymentResult:
        self.refund_calls += 1
        if not self.should_succeed:
            return PaymentResult(
                success=False,
                provider=self._provider,
                transaction_id="",
                failure_reason="Refund rejected in fake gateway.",
            )
        return PaymentResult(
            success=True,
            provider=self._provider,
            transaction_id=f"REV-{transaction_id}",
        )


class FakePaymentGatewayResolver(PaymentGatewayResolver):
    def __init__(self) -> None:
        self.gateways: dict[PaymentProvider, FakePaymentGateway] = {
            p: FakePaymentGateway(p) for p in PaymentProvider
        }

    def resolve(self, provider: PaymentProvider) -> PaymentGateway:
        return self.gateways[provider]


def _setup_world() -> tuple[
    FakeEventRepository,
    FakeSeatRepository,
    FakeReservationRepository,
    FakeOrderRepository,
    FakeIdempotencyStore,
    FakePaymentGatewayResolver,
    InMemoryLockManager,
    FakeClock,
    InMemoryEventBus,
    RecordingObserver,
    UUID,
    list[UUID],
]:
    now = datetime(2026, 12, 25, 12, 0, 0, tzinfo=UTC)
    clock = FakeClock(now)
    event_repo = FakeEventRepository()
    seat_repo = FakeSeatRepository()
    res_repo = FakeReservationRepository()
    order_repo = FakeOrderRepository()
    idem_store = FakeIdempotencyStore()
    resolver = FakePaymentGatewayResolver()
    lock_mgr = InMemoryLockManager()
    bus = InMemoryEventBus()
    observer = RecordingObserver()
    bus.subscribe(DomainEvent, observer)

    event_id = uuid4()
    event_repo.save(
        Event(
            id=event_id,
            title="Pulse Summit",
            description="Sprint 2 test event",
            venue="Hall A",
            starts_at=now + timedelta(days=10),
            sale_starts_at=now - timedelta(hours=1),
            organizer_id=50,
            status=EventStatus.PUBLISHED,
            created_at=now,
        )
    )
    seats = [
        Seat(
            id=uuid4(),
            event_id=event_id,
            code=SeatCode("VIP", "A", idx),
            price=Money(10000, "USD"),
        )
        for idx in range(1, 6)
    ]
    seat_repo.bulk_create(seats)
    return (
        event_repo,
        seat_repo,
        res_repo,
        order_repo,
        idem_store,
        resolver,
        lock_mgr,
        clock,
        bus,
        observer,
        event_id,
        [s.id for s in seats],
    )


def test_ticket_code_and_order_entity_invariants() -> None:
    event_id = uuid4()
    order_id = uuid4()
    code = TicketCode.generate(
        event_id=event_id,
        seat_code=SeatCode("VIP", "A", 7),
        order_id=order_id,
    )
    assert str(code).startswith(f"PS-{event_id.hex[:8].upper()}-VIP-A-7-")
    with pytest.raises(ValidationError):
        TicketCode("BAD-TICKET")

    now = datetime(2026, 12, 25, 12, 0, 0, tzinfo=UTC)
    order = Order(
        id=order_id,
        reservation_id=uuid4(),
        event_id=event_id,
        seat_id=uuid4(),
        user_id=1,
        amount=Money(10000, "USD"),
        provider=PaymentProvider.MODERN_CARD,
        status=OrderStatus.PENDING,
        transaction_id=None,
        ticket_code=None,
        idempotency_key="k1",
        created_at=now,
        updated_at=now,
    )
    with pytest.raises(InvalidOrderTransitionError):
        order.mark_refunded(now=now)
    order.mark_paid(transaction_id="TX-1", ticket_code=code, now=now)
    with pytest.raises(InvalidOrderTransitionError):
        order.mark_failed(now=now)
    order.mark_refunded(now=now)
    assert order.status == OrderStatus.REFUNDED
    with pytest.raises(InvalidOrderTransitionError):
        order.mark_refunded(now=now)


@pytest.mark.parametrize("provider", list(PaymentProvider))
def test_checkout_happy_path_and_idempotent_replay_all_providers(
    provider: PaymentProvider,
) -> None:
    (
        event_repo,
        seat_repo,
        res_repo,
        order_repo,
        idem_store,
        resolver,
        lock_mgr,
        clock,
        bus,
        observer,
        event_id,
        seat_ids,
    ) = _setup_world()

    reserve_uc = ReserveSeatUseCase(
        event_repository=event_repo,
        seat_repository=seat_repo,
        reservation_repository=res_repo,
        lock_manager=lock_mgr,
        clock=clock,
        event_bus=bus,
    )
    checkout_uc = CheckoutReservationUseCase(
        reservation_repository=res_repo,
        seat_repository=seat_repo,
        event_repository=event_repo,
        order_repository=order_repo,
        idempotency_store=idem_store,
        payment_gateway_resolver=resolver,
        lock_manager=lock_mgr,
        clock=clock,
        event_bus=bus,
    )

    hold = reserve_uc.execute(
        ReserveSeatInputDTO(event_id=event_id, seat_id=seat_ids[0], user_id=1)
    )
    first = checkout_uc.execute(
        CheckoutRequestDTO(
            reservation_id=hold.id,
            user_id=1,
            payment_provider=provider,
            idempotency_key="idem-same-1",
        )
    )
    assert first.idempotent_replay is False
    assert first.order.status == "PAID"
    assert first.order.ticket_code is not None
    assert resolver.gateways[provider].charge_calls == 1

    seat = seat_repo.get_by_id(seat_ids[0])
    assert seat is not None
    assert seat.status == "CONFIRMED"
    assert any(isinstance(ev, OrderPaidEvent) for ev in observer.events)

    # Identical retry replays exact same order without charging gateway again.
    replay = checkout_uc.execute(
        CheckoutRequestDTO(
            reservation_id=hold.id,
            user_id=1,
            payment_provider=provider,
            idempotency_key="idem-same-1",
        )
    )
    assert replay.idempotent_replay is True
    assert replay.order.id == first.order.id
    assert resolver.gateways[provider].charge_calls == 1

    # Different payload with same idempotency key -> IdempotencyConflictError.
    other_provider = (
        PaymentProvider.WALLET
        if provider != PaymentProvider.WALLET
        else PaymentProvider.MODERN_CARD
    )
    with pytest.raises(IdempotencyConflictError):
        checkout_uc.execute(
            CheckoutRequestDTO(
                reservation_id=hold.id,
                user_id=1,
                payment_provider=other_provider,
                idempotency_key="idem-same-1",
            )
        )


def test_checkout_decline_keeps_reservation_and_handles_expiry_and_ownership() -> None:
    (
        event_repo,
        seat_repo,
        res_repo,
        order_repo,
        idem_store,
        resolver,
        lock_mgr,
        clock,
        bus,
        observer,
        event_id,
        seat_ids,
    ) = _setup_world()

    reserve_uc = ReserveSeatUseCase(
        event_repository=event_repo,
        seat_repository=seat_repo,
        reservation_repository=res_repo,
        lock_manager=lock_mgr,
        clock=clock,
        event_bus=bus,
    )
    checkout_uc = CheckoutReservationUseCase(
        reservation_repository=res_repo,
        seat_repository=seat_repo,
        event_repository=event_repo,
        order_repository=order_repo,
        idempotency_store=idem_store,
        payment_gateway_resolver=resolver,
        lock_manager=lock_mgr,
        clock=clock,
        event_bus=bus,
    )

    hold = reserve_uc.execute(
        ReserveSeatInputDTO(event_id=event_id, seat_id=seat_ids[0], user_id=1, hold_ttl_seconds=120)
    )
    with pytest.raises(PermissionDeniedError):
        checkout_uc.execute(
            CheckoutRequestDTO(
                reservation_id=hold.id,
                user_id=2,
                payment_provider=PaymentProvider.MODERN_CARD,
                idempotency_key="k-wrong-user",
            )
        )

    resolver.gateways[PaymentProvider.MODERN_CARD].should_succeed = False
    with pytest.raises(PaymentFailedError):
        checkout_uc.execute(
            CheckoutRequestDTO(
                reservation_id=hold.id,
                user_id=1,
                payment_provider=PaymentProvider.MODERN_CARD,
                idempotency_key="k-decline",
            )
        )
    assert any(isinstance(ev, OrderFailedEvent) for ev in observer.events)
    still_active = res_repo.get_by_id(hold.id)
    assert still_active is not None
    assert still_active.status == ReservationStatus.ACTIVE

    # Advance past expiry -> checkout fails and releases seat back to AVAILABLE.
    clock.advance(timedelta(seconds=121))
    with pytest.raises(ReservationExpiredError):
        checkout_uc.execute(
            CheckoutRequestDTO(
                reservation_id=hold.id,
                user_id=1,
                payment_provider=PaymentProvider.WALLET,
                idempotency_key="k-expired",
            )
        )
    freed = seat_repo.get_by_id(seat_ids[0])
    assert freed is not None
    assert freed.status == "AVAILABLE"


def test_anti_scalping_limit_refund_analytics_and_expiry_sweeper() -> None:
    (
        event_repo,
        seat_repo,
        res_repo,
        order_repo,
        idem_store,
        resolver,
        lock_mgr,
        clock,
        bus,
        observer,
        event_id,
        seat_ids,
    ) = _setup_world()

    reserve_uc = ReserveSeatUseCase(
        event_repository=event_repo,
        seat_repository=seat_repo,
        reservation_repository=res_repo,
        lock_manager=lock_mgr,
        clock=clock,
        event_bus=bus,
        max_active_holds_per_event=2,
    )
    checkout_uc = CheckoutReservationUseCase(
        reservation_repository=res_repo,
        seat_repository=seat_repo,
        event_repository=event_repo,
        order_repository=order_repo,
        idempotency_store=idem_store,
        payment_gateway_resolver=resolver,
        lock_manager=lock_mgr,
        clock=clock,
        event_bus=bus,
    )
    refund_uc = RefundOrderUseCase(
        order_repository=order_repo,
        seat_repository=seat_repo,
        payment_gateway_resolver=resolver,
        lock_manager=lock_mgr,
        clock=clock,
        event_bus=bus,
    )
    analytics_uc = GetOrganizerAnalyticsUseCase(
        event_repository=event_repo,
        seat_repository=seat_repo,
        order_repository=order_repo,
    )
    expire_uc = ExpireStaleReservationsUseCase(
        reservation_repository=res_repo,
        seat_repository=seat_repo,
        lock_manager=lock_mgr,
        clock=clock,
        event_bus=bus,
    )

    h1 = reserve_uc.execute(
        ReserveSeatInputDTO(event_id=event_id, seat_id=seat_ids[0], user_id=1, hold_ttl_seconds=60)
    )
    reserve_uc.execute(
        ReserveSeatInputDTO(event_id=event_id, seat_id=seat_ids[1], user_id=1, hold_ttl_seconds=60)
    )
    with pytest.raises(ReservationLimitExceededError):
        reserve_uc.execute(
            ReserveSeatInputDTO(
                event_id=event_id, seat_id=seat_ids[2], user_id=1, hold_ttl_seconds=60
            )
        )

    paid = checkout_uc.execute(
        CheckoutRequestDTO(
            reservation_id=h1.id,
            user_id=1,
            payment_provider=PaymentProvider.WALLET,
            idempotency_key="k-pay-1",
        )
    )

    assert len(ListUserOrdersUseCase(order_repository=order_repo).execute(user_id=1)) == 1
    with pytest.raises(PermissionDeniedError):
        GetOrderDetailUseCase(order_repository=order_repo).execute(
            order_id=paid.order.id, actor_user_id=2, actor_role=UserRole.CUSTOMER
        )

    stats_before = analytics_uc.execute(
        event_id=event_id, actor_user_id=50, actor_role=UserRole.ORGANIZER
    )
    assert stats_before.confirmed_seats == 1
    assert stats_before.held_seats == 1
    assert stats_before.gross_revenue_cents == 10000
    assert stats_before.conversion_rate_percent == 20.0

    with pytest.raises(PermissionDeniedError):
        analytics_uc.execute(event_id=event_id, actor_user_id=99, actor_role=UserRole.ORGANIZER)

    with pytest.raises(PermissionDeniedError):
        refund_uc.execute(
            RefundOrderInputDTO(
                order_id=paid.order.id, actor_user_id=2, actor_role=UserRole.CUSTOMER
            )
        )

    refunded = refund_uc.execute(
        RefundOrderInputDTO(order_id=paid.order.id, actor_user_id=1, actor_role=UserRole.CUSTOMER)
    )
    assert refunded.status == "REFUNDED"
    assert any(isinstance(ev, OrderRefundedEvent) for ev in observer.events)
    with pytest.raises(InvalidOrderTransitionError):
        refund_uc.execute(
            RefundOrderInputDTO(
                order_id=paid.order.id, actor_user_id=1, actor_role=UserRole.CUSTOMER
            )
        )

    # Advance past hold 2 expiry and run sweeper.
    clock.advance(timedelta(seconds=61))
    reclaimed = expire_uc.execute()
    assert reclaimed == 1
    assert any(isinstance(ev, ReservationExpiredEvent) for ev in observer.events)
