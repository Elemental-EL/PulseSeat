"""Structured JSON audit observer subscribed to PulseSeat domain events."""

from __future__ import annotations

import structlog

from src.domain.events import (
    DomainEvent,
    EventCreatedEvent,
    ReservationCancelledEvent,
    SeatHeldEvent,
)
from src.domain.interfaces.event_bus import EventHandler

audit_logger = structlog.get_logger("pulseseat.audit")


class StructuredAuditObserver(EventHandler):
    """Logs immutable structured audit records for domain state transitions."""

    def handle(self, event: DomainEvent) -> None:
        if isinstance(event, EventCreatedEvent):
            audit_logger.info(
                "event_created",
                event_id=str(event.event_id),
                organizer_id=event.organizer_id,
                title=event.title,
                seat_count=event.seat_count,
                occurred_at=event.occurred_at.isoformat(),
            )
        elif isinstance(event, SeatHeldEvent):
            audit_logger.info(
                "seat_held",
                reservation_id=str(event.reservation_id),
                event_id=str(event.event_id),
                seat_id=str(event.seat_id),
                seat_code=event.seat_code,
                user_id=event.user_id,
                expires_at=event.expires_at.isoformat(),
                occurred_at=event.occurred_at.isoformat(),
            )
        elif isinstance(event, ReservationCancelledEvent):
            audit_logger.info(
                "reservation_cancelled",
                reservation_id=str(event.reservation_id),
                event_id=str(event.event_id),
                seat_id=str(event.seat_id),
                user_id=event.user_id,
                occurred_at=event.occurred_at.isoformat(),
            )
        else:
            audit_logger.info(
                "domain_event_observed",
                event_type=type(event).__name__,
                occurred_at=event.occurred_at.isoformat(),
            )
