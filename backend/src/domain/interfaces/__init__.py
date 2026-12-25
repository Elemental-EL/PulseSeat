"""Domain outbound ports (Abstract Base Classes) enforcing DIP & ISP."""

from __future__ import annotations

from src.domain.interfaces.clock import Clock
from src.domain.interfaces.event_bus import EventBus, EventHandler
from src.domain.interfaces.lock_manager import LockManager
from src.domain.interfaces.payment_gateway import PaymentGateway, PaymentGatewayResolver
from src.domain.interfaces.repositories import (
    AuditWriter,
    EventRepository,
    IdempotencyRecord,
    IdempotencyStore,
    OrderRepository,
    ReservationRepository,
    SeatAvailabilityCounts,
    SeatRepository,
)

__all__ = [
    "AuditWriter",
    "Clock",
    "EventBus",
    "EventHandler",
    "EventRepository",
    "IdempotencyRecord",
    "IdempotencyStore",
    "LockManager",
    "OrderRepository",
    "PaymentGateway",
    "PaymentGatewayResolver",
    "ReservationRepository",
    "SeatAvailabilityCounts",
    "SeatRepository",
]
