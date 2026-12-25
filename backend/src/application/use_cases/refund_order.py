"""RefundOrderUseCase issuing gateway refunds and transitioning seat/order state."""

from __future__ import annotations

from src.application.dtos.orders import OrderDTO, RefundOrderInputDTO
from src.application.use_cases.orders import to_order_dto
from src.domain.entities.order import OrderStatus
from src.domain.events import OrderRefundedEvent
from src.domain.exceptions import (
    EntityNotFoundError,
    InvalidOrderTransitionError,
    PaymentFailedError,
    PermissionDeniedError,
    SeatAlreadyLockedError,
)
from src.domain.interfaces.clock import Clock
from src.domain.interfaces.event_bus import EventBus
from src.domain.interfaces.lock_manager import LockManager
from src.domain.interfaces.payment_gateway import PaymentGatewayResolver
from src.domain.interfaces.repositories import OrderRepository, SeatRepository
from src.domain.value_objects.role import UserRole


class RefundOrderUseCase:
    """Refunds a PAID order owned by the actor (or ADMIN) and marks the seat REFUNDED."""

    def __init__(
        self,
        *,
        order_repository: OrderRepository,
        seat_repository: SeatRepository,
        payment_gateway_resolver: PaymentGatewayResolver,
        lock_manager: LockManager,
        clock: Clock,
        event_bus: EventBus,
        lock_ttl_seconds: int = 15,
    ) -> None:
        self._order_repository = order_repository
        self._seat_repository = seat_repository
        self._payment_gateway_resolver = payment_gateway_resolver
        self._lock_manager = lock_manager
        self._clock = clock
        self._event_bus = event_bus
        self._lock_ttl_seconds = lock_ttl_seconds

    def execute(self, command: RefundOrderInputDTO) -> OrderDTO:
        initial = self._order_repository.get_by_id(command.order_id)
        if initial is None:
            raise EntityNotFoundError(f"Order '{command.order_id}' not found.")
        if initial.user_id != command.actor_user_id and command.actor_role != UserRole.ADMIN:
            raise PermissionDeniedError("Not authorized to refund this order.")

        lock_key = f"lock:seat:{initial.event_id}:{initial.seat_id}"
        token = self._lock_manager.acquire(lock_key, self._lock_ttl_seconds)
        if token is None:
            raise SeatAlreadyLockedError(
                "Seat is currently locked by another request. Please retry."
            )

        try:
            order = self._order_repository.get_by_id(command.order_id)
            if order is None:
                raise EntityNotFoundError(f"Order '{command.order_id}' not found.")
            if order.status != OrderStatus.PAID or order.transaction_id is None:
                raise InvalidOrderTransitionError(
                    f"Cannot refund order in '{order.status}' status; only PAID orders qualify."
                )

            gateway = self._payment_gateway_resolver.resolve(order.provider)
            refund_result = gateway.refund(order.transaction_id, order.amount)
            if not refund_result.success:
                raise PaymentFailedError(refund_result.failure_reason or "Payment refund failed.")

            seat = self._seat_repository.get_by_id(order.seat_id)
            if seat is None:
                raise EntityNotFoundError(f"Seat '{order.seat_id}' not found.")

            now = self._clock.now()
            seat.refund()
            order.mark_refunded(now=now)

            self._seat_repository.save(seat)
            self._order_repository.save(order)

            self._event_bus.publish(
                OrderRefundedEvent(
                    occurred_at=now,
                    order_id=order.id,
                    reservation_id=order.reservation_id,
                    event_id=order.event_id,
                    seat_id=seat.id,
                    user_id=order.user_id,
                    amount_cents=order.amount.amount_cents,
                    currency=order.amount.currency,
                    provider=order.provider.value,
                    transaction_id=refund_result.transaction_id,
                )
            )
            return to_order_dto(order)
        finally:
            self._lock_manager.release(lock_key, token)
