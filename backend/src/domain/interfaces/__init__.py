"""Domain outbound ports (Abstract Base Classes) enforcing DIP."""

from __future__ import annotations

from src.domain.interfaces.event_bus import DomainEvent, DomainEventSubscriber, EventBus
from src.domain.interfaces.lock_manager import DistributedLockManager
from src.domain.interfaces.payment_gateway import PaymentGateway, PaymentReceipt
from src.domain.interfaces.repositories import (
    EventRepository,
    OrderRepository,
    ReservationRepository,
    SeatRepository,
)

__all__ = [
    "DistributedLockManager",
    "DomainEvent",
    "DomainEventSubscriber",
    "EventBus",
    "EventRepository",
    "OrderRepository",
    "PaymentGateway",
    "PaymentReceipt",
    "ReservationRepository",
    "SeatRepository",
]
