"""Immutable DTOs for checkout, orders, refunds, and organizer analytics."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from src.domain.value_objects.payment import PaymentProvider
from src.domain.value_objects.role import UserRole


@dataclass(frozen=True, slots=True)
class CheckoutRequestDTO:
    """Inbound command payload to pay for an active seat reservation."""

    reservation_id: UUID
    user_id: int
    payment_provider: PaymentProvider
    idempotency_key: str


@dataclass(frozen=True, slots=True)
class OrderDTO:
    """Outbound representation of a ticket order."""

    id: UUID
    reservation_id: UUID
    event_id: UUID
    seat_id: UUID
    user_id: int
    amount_cents: int
    currency: str
    provider: str
    status: str
    transaction_id: str | None
    ticket_code: str | None
    idempotency_key: str
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class CheckoutResultDTO:
    """Checkout outcome indicating whether the response was served via idempotent replay."""

    order: OrderDTO
    idempotent_replay: bool


@dataclass(frozen=True, slots=True)
class RefundOrderInputDTO:
    """Inbound command payload for refunding a paid order."""

    order_id: UUID
    actor_user_id: int
    actor_role: UserRole


@dataclass(frozen=True, slots=True)
class EventAnalyticsDTO:
    """Aggregated inventory and revenue telemetry for an organizer's event."""

    event_id: UUID
    title: str
    total_seats: int
    available_seats: int
    held_seats: int
    confirmed_seats: int
    refunded_seats: int
    paid_orders_count: int
    refunded_orders_count: int
    gross_revenue_cents: int
    currency: str
    conversion_rate_percent: float
