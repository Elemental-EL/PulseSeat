"""Domain outbound ports (Abstract Base Classes) enforcing DIP & ISP."""

from __future__ import annotations

from src.domain.interfaces.clock import Clock
from src.domain.interfaces.event_bus import EventBus, EventHandler
from src.domain.interfaces.lock_manager import LockManager
from src.domain.interfaces.payment_gateway import PaymentGateway, PaymentReceipt
from src.domain.interfaces.repositories import (
    EventRepository,
    OrderRepository,
    ReservationRepository,
    SeatAvailabilityCounts,
    SeatRepository,
)

__all__ = [
    "Clock",
    "EventBus",
    "EventHandler",
    "EventRepository",
    "LockManager",
    "OrderRepository",
    "PaymentGateway",
    "PaymentReceipt",
    "ReservationRepository",
    "SeatAvailabilityCounts",
    "SeatRepository",
]
