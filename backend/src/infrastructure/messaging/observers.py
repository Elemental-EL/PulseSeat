"""Concrete domain event observers for durable auditing, Celery notifications, and metrics."""

from __future__ import annotations

import structlog

from src.domain.events import (
    DomainEvent,
    EventCreatedEvent,
    OrderFailedEvent,
    OrderPaidEvent,
    OrderRefundedEvent,
    ReservationCancelledEvent,
    ReservationExpiredEvent,
    SeatHeldEvent,
)
from src.domain.interfaces.event_bus import EventHandler
from src.domain.interfaces.repositories import AuditWriter
from src.infrastructure.messaging.tasks import (
    send_refund_confirmation_task,
    send_ticket_confirmation_task,
)
from src.infrastructure.observability.metrics import (
    CHECKOUT_REQUESTS_TOTAL,
    ORDERS_REFUNDED_TOTAL,
    RESERVATIONS_TOTAL,
)

logger = structlog.get_logger("pulseseat.observers")


class PersistentAuditObserver(EventHandler):
    """Persists domain events through the injected AuditWriter port."""

    def __init__(self, *, audit_writer: AuditWriter) -> None:
        self._audit_writer = audit_writer

    def handle(self, event: DomainEvent) -> None:
        if isinstance(event, EventCreatedEvent):
            self._audit_writer.record(
                event_type="EVENT_CREATED",
                actor_id=event.organizer_id,
                aggregate_id=str(event.event_id),
                payload={
                    "event_id": str(event.event_id),
                    "title": event.title,
                    "seat_count": event.seat_count,
                },
                created_at=event.occurred_at,
            )
        elif isinstance(event, SeatHeldEvent):
            self._audit_writer.record(
                event_type="SEAT_HELD",
                actor_id=event.user_id,
                aggregate_id=str(event.reservation_id),
                payload={
                    "reservation_id": str(event.reservation_id),
                    "event_id": str(event.event_id),
                    "seat_id": str(event.seat_id),
                    "seat_code": event.seat_code,
                    "expires_at": event.expires_at.isoformat(),
                },
                created_at=event.occurred_at,
            )
        elif isinstance(event, ReservationCancelledEvent):
            self._audit_writer.record(
                event_type="RESERVATION_CANCELLED",
                actor_id=event.user_id,
                aggregate_id=str(event.reservation_id),
                payload={
                    "reservation_id": str(event.reservation_id),
                    "event_id": str(event.event_id),
                    "seat_id": str(event.seat_id),
                },
                created_at=event.occurred_at,
            )
        elif isinstance(event, ReservationExpiredEvent):
            self._audit_writer.record(
                event_type="RESERVATION_EXPIRED",
                actor_id=event.user_id,
                aggregate_id=str(event.reservation_id),
                payload={
                    "reservation_id": str(event.reservation_id),
                    "event_id": str(event.event_id),
                    "seat_id": str(event.seat_id),
                },
                created_at=event.occurred_at,
            )
        elif isinstance(event, OrderPaidEvent):
            self._audit_writer.record(
                event_type="ORDER_PAID",
                actor_id=event.user_id,
                aggregate_id=str(event.order_id),
                payload={
                    "reservation_id": str(event.reservation_id),
                    "event_id": str(event.event_id),
                    "seat_id": str(event.seat_id),
                    "amount_cents": event.amount_cents,
                    "currency": event.currency,
                    "provider": event.provider,
                    "transaction_id": event.transaction_id,
                    "ticket_code": event.ticket_code,
                },
                created_at=event.occurred_at,
            )
        elif isinstance(event, OrderFailedEvent):
            self._audit_writer.record(
                event_type="ORDER_FAILED",
                actor_id=event.user_id,
                aggregate_id=str(event.order_id),
                payload={
                    "reservation_id": str(event.reservation_id),
                    "event_id": str(event.event_id),
                    "seat_id": str(event.seat_id),
                    "provider": event.provider,
                    "reason": event.reason,
                },
                created_at=event.occurred_at,
            )
        elif isinstance(event, OrderRefundedEvent):
            self._audit_writer.record(
                event_type="ORDER_REFUNDED",
                actor_id=event.user_id,
                aggregate_id=str(event.order_id),
                payload={
                    "reservation_id": str(event.reservation_id),
                    "event_id": str(event.event_id),
                    "seat_id": str(event.seat_id),
                    "provider": event.provider,
                    "amount_cents": event.amount_cents,
                    "currency": event.currency,
                    "transaction_id": event.transaction_id,
                },
                created_at=event.occurred_at,
            )


class CeleryNotificationObserver(EventHandler):
    """Enqueues asynchronous Celery notification tasks upon order payment/refund."""

    def handle(self, event: DomainEvent) -> None:
        if isinstance(event, OrderPaidEvent):
            try:
                send_ticket_confirmation_task.delay(
                    order_id=str(event.order_id),
                    user_id=event.user_id,
                    ticket_code=event.ticket_code,
                    event_title=event.event_title,
                )
            except Exception:
                logger.warning(
                    "celery_ticket_notification_enqueue_failed",
                    order_id=str(event.order_id),
                    exc_info=True,
                )
        elif isinstance(event, OrderRefundedEvent):
            try:
                send_refund_confirmation_task.delay(
                    order_id=str(event.order_id),
                    user_id=event.user_id,
                )
            except Exception:
                logger.warning(
                    "celery_refund_notification_enqueue_failed",
                    order_id=str(event.order_id),
                    exc_info=True,
                )


class MetricsObserver(EventHandler):
    """Updates bounded-cardinality Prometheus business counters from domain events."""

    def handle(self, event: DomainEvent) -> None:
        if isinstance(event, SeatHeldEvent):
            RESERVATIONS_TOTAL.labels(outcome="held").inc()
        elif isinstance(event, ReservationCancelledEvent):
            RESERVATIONS_TOTAL.labels(outcome="cancelled").inc()
        elif isinstance(event, ReservationExpiredEvent):
            RESERVATIONS_TOTAL.labels(outcome="expired").inc()
        elif isinstance(event, OrderPaidEvent):
            CHECKOUT_REQUESTS_TOTAL.labels(provider=event.provider, outcome="paid").inc()
        elif isinstance(event, OrderFailedEvent):
            CHECKOUT_REQUESTS_TOTAL.labels(provider=event.provider, outcome="failed").inc()
        elif isinstance(event, OrderRefundedEvent):
            ORDERS_REFUNDED_TOTAL.labels(provider=event.provider).inc()
