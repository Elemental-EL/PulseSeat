"""GetOrganizerAnalyticsUseCase computing inventory breakdown and gross revenue."""

from __future__ import annotations

from uuid import UUID

from src.application.dtos.orders import EventAnalyticsDTO
from src.domain.entities.order import OrderStatus
from src.domain.exceptions import EntityNotFoundError, PermissionDeniedError
from src.domain.interfaces.repositories import (
    EventRepository,
    OrderRepository,
    SeatRepository,
)
from src.domain.states.seat_state import SeatStatus
from src.domain.value_objects.role import UserRole


class GetOrganizerAnalyticsUseCase:
    """Returns seat-state counts, order counts, gross revenue, and conversion rate."""

    def __init__(
        self,
        *,
        event_repository: EventRepository,
        seat_repository: SeatRepository,
        order_repository: OrderRepository,
    ) -> None:
        self._event_repository = event_repository
        self._seat_repository = seat_repository
        self._order_repository = order_repository

    def execute(
        self,
        *,
        event_id: UUID,
        actor_user_id: int,
        actor_role: UserRole,
    ) -> EventAnalyticsDTO:
        event = self._event_repository.get_by_id(event_id)
        if event is None:
            raise EntityNotFoundError(f"Event '{event_id}' not found.")

        is_owner = actor_role == UserRole.ORGANIZER and event.organizer_id == actor_user_id
        if actor_role != UserRole.ADMIN and not is_owner:
            raise PermissionDeniedError("Not authorized to view analytics for this event.")

        seats = self._seat_repository.list_by_event(event_id)
        total_seats = len(seats)
        available_seats = sum(1 for s in seats if s.status == SeatStatus.AVAILABLE.value)
        held_seats = sum(1 for s in seats if s.status == SeatStatus.HELD.value)
        confirmed_seats = sum(1 for s in seats if s.status == SeatStatus.CONFIRMED.value)
        refunded_seats = sum(1 for s in seats if s.status == SeatStatus.REFUNDED.value)

        orders = self._order_repository.list_by_event(event_id)
        paid_orders = [o for o in orders if o.status == OrderStatus.PAID]
        refunded_orders = [o for o in orders if o.status == OrderStatus.REFUNDED]
        gross_revenue_cents = sum(o.amount.amount_cents for o in paid_orders)
        currency = seats[0].price.currency if seats else "USD"
        conversion_rate = round((confirmed_seats / total_seats) * 100.0, 2) if total_seats else 0.0

        return EventAnalyticsDTO(
            event_id=event.id,
            title=event.title,
            total_seats=total_seats,
            available_seats=available_seats,
            held_seats=held_seats,
            confirmed_seats=confirmed_seats,
            refunded_seats=refunded_seats,
            paid_orders_count=len(paid_orders),
            refunded_orders_count=len(refunded_orders),
            gross_revenue_cents=gross_revenue_cents,
            currency=currency,
            conversion_rate_percent=conversion_rate,
        )
