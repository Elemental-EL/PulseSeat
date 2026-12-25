"""CheckoutReservationUseCase with idempotency fingerprinting and distributed locking."""

from __future__ import annotations

import hashlib
from uuid import uuid4

from src.application.dtos.orders import CheckoutRequestDTO, CheckoutResultDTO
from src.application.use_cases.orders import to_order_dto
from src.domain.entities.order import Order, OrderStatus
from src.domain.entities.reservation import ReservationStatus
from src.domain.events import OrderFailedEvent, OrderPaidEvent
from src.domain.exceptions import (
    EntityNotFoundError,
    IdempotencyConflictError,
    InvalidSeatTransitionError,
    PaymentFailedError,
    PermissionDeniedError,
    ReservationExpiredError,
    SeatAlreadyLockedError,
    ValidationError,
)
from src.domain.interfaces.clock import Clock
from src.domain.interfaces.event_bus import EventBus
from src.domain.interfaces.lock_manager import LockManager
from src.domain.interfaces.payment_gateway import PaymentGatewayResolver
from src.domain.interfaces.repositories import (
    EventRepository,
    IdempotencyRecord,
    IdempotencyStore,
    OrderRepository,
    ReservationRepository,
    SeatRepository,
)
from src.domain.states.seat_state import SeatStatus
from src.domain.value_objects.ticket_code import TicketCode


class CheckoutReservationUseCase:
    """Converts an active seat hold into a paid order with idempotent replay safety."""

    def __init__(
        self,
        *,
        reservation_repository: ReservationRepository,
        seat_repository: SeatRepository,
        event_repository: EventRepository,
        order_repository: OrderRepository,
        idempotency_store: IdempotencyStore,
        payment_gateway_resolver: PaymentGatewayResolver,
        lock_manager: LockManager,
        clock: Clock,
        event_bus: EventBus,
        lock_ttl_seconds: int = 15,
    ) -> None:
        self._reservation_repository = reservation_repository
        self._seat_repository = seat_repository
        self._event_repository = event_repository
        self._order_repository = order_repository
        self._idempotency_store = idempotency_store
        self._payment_gateway_resolver = payment_gateway_resolver
        self._lock_manager = lock_manager
        self._clock = clock
        self._event_bus = event_bus
        self._lock_ttl_seconds = lock_ttl_seconds

    def _check_idempotency(
        self, *, key: str, user_id: int, fingerprint: str
    ) -> CheckoutResultDTO | None:
        record = self._idempotency_store.get(key, user_id)
        if record is None:
            return None
        if record.request_fingerprint != fingerprint:
            raise IdempotencyConflictError(
                "Idempotency-Key was already used with a different checkout request payload."
            )
        stored_order = self._order_repository.get_by_id(record.order_id)
        if stored_order is None:
            raise EntityNotFoundError(
                f"Order '{record.order_id}' referenced by idempotency key not found."
            )
        return CheckoutResultDTO(order=to_order_dto(stored_order), idempotent_replay=True)

    def execute(self, command: CheckoutRequestDTO) -> CheckoutResultDTO:
        normalized_key = command.idempotency_key.strip()
        if not normalized_key or len(normalized_key) > 128:
            raise ValidationError("Idempotency-Key must be 1-128 non-whitespace characters.")

        fingerprint = hashlib.sha256(
            f"{command.reservation_id}:{command.payment_provider.value}".encode()
        ).hexdigest()

        replay = self._check_idempotency(
            key=normalized_key, user_id=command.user_id, fingerprint=fingerprint
        )
        if replay is not None:
            return replay

        lock_key = f"lock:checkout:{command.reservation_id}"
        token = self._lock_manager.acquire(lock_key, self._lock_ttl_seconds)
        if token is None:
            raise SeatAlreadyLockedError(
                "Checkout is already in progress for this reservation. Please retry."
            )

        try:
            replay = self._check_idempotency(
                key=normalized_key, user_id=command.user_id, fingerprint=fingerprint
            )
            if replay is not None:
                return replay

            reservation = self._reservation_repository.get_by_id(command.reservation_id)
            if reservation is None:
                raise EntityNotFoundError(f"Reservation '{command.reservation_id}' not found.")
            if reservation.user_id != command.user_id:
                raise PermissionDeniedError("Not authorized to check out this reservation.")

            now = self._clock.now()
            if reservation.status == ReservationStatus.EXPIRED or (
                reservation.status == ReservationStatus.ACTIVE and reservation.is_expired(now)
            ):
                if reservation.status == ReservationStatus.ACTIVE:
                    reservation.expire()
                    self._reservation_repository.save(reservation)
                    expired_seat = self._seat_repository.get_by_id(reservation.seat_id)
                    if expired_seat is not None and expired_seat.status == SeatStatus.HELD.value:
                        expired_seat.release()
                        self._seat_repository.save(expired_seat)
                raise ReservationExpiredError("Reservation has expired and cannot be checked out.")

            if reservation.status != ReservationStatus.ACTIVE:
                raise InvalidSeatTransitionError(
                    f"Reservation in '{reservation.status}' status cannot be checked out."
                )

            seat = self._seat_repository.get_by_id(reservation.seat_id)
            if seat is None:
                raise EntityNotFoundError(f"Seat '{reservation.seat_id}' not found.")
            event = self._event_repository.get_by_id(reservation.event_id)
            if event is None:
                raise EntityNotFoundError(f"Event '{reservation.event_id}' not found.")

            order = Order(
                id=uuid4(),
                reservation_id=reservation.id,
                event_id=event.id,
                seat_id=seat.id,
                user_id=command.user_id,
                amount=seat.price,
                provider=command.payment_provider,
                status=OrderStatus.PENDING,
                transaction_id=None,
                ticket_code=None,
                idempotency_key=normalized_key,
                created_at=now,
                updated_at=now,
            )

            gateway = self._payment_gateway_resolver.resolve(command.payment_provider)
            payment_result = gateway.charge(
                seat.price,
                reference_id=str(reservation.id),
                metadata={
                    "event_id": str(event.id),
                    "seat_code": str(seat.code),
                    "idempotency_key": normalized_key,
                },
            )

            if not payment_result.success:
                reason = payment_result.failure_reason or "Payment declined."
                order.mark_failed(now=now)
                self._order_repository.save(order)
                self._event_bus.publish(
                    OrderFailedEvent(
                        occurred_at=now,
                        order_id=order.id,
                        reservation_id=reservation.id,
                        event_id=event.id,
                        seat_id=seat.id,
                        user_id=command.user_id,
                        amount_cents=seat.price.amount_cents,
                        currency=seat.price.currency,
                        provider=command.payment_provider.value,
                        reason=reason,
                    )
                )
                raise PaymentFailedError(reason)

            seat.confirm()
            reservation.confirm()
            ticket_code = TicketCode.generate(
                event_id=event.id,
                seat_code=seat.code,
                order_id=order.id,
            )
            order.mark_paid(
                transaction_id=payment_result.transaction_id,
                ticket_code=ticket_code,
                now=now,
            )

            self._seat_repository.save(seat)
            self._reservation_repository.save(reservation)
            self._order_repository.save(order)
            self._idempotency_store.save(
                IdempotencyRecord(
                    key=normalized_key,
                    user_id=command.user_id,
                    request_fingerprint=fingerprint,
                    order_id=order.id,
                    created_at=now,
                )
            )

            self._event_bus.publish(
                OrderPaidEvent(
                    occurred_at=now,
                    order_id=order.id,
                    reservation_id=reservation.id,
                    event_id=event.id,
                    seat_id=seat.id,
                    user_id=command.user_id,
                    amount_cents=order.amount.amount_cents,
                    currency=order.amount.currency,
                    provider=order.provider.value,
                    transaction_id=payment_result.transaction_id,
                    ticket_code=str(ticket_code),
                    event_title=event.title,
                )
            )
            return CheckoutResultDTO(order=to_order_dto(order), idempotent_replay=False)
        finally:
            self._lock_manager.release(lock_key, token)
