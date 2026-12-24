"""Use case for fetching an event along with its sorted seat map."""

from __future__ import annotations

from uuid import UUID

from src.application.dtos.events import EventSeatMapDTO, EventSummaryDTO, SeatItemDTO
from src.domain.entities.event import EventStatus
from src.domain.exceptions import EntityNotFoundError
from src.domain.interfaces.clock import Clock
from src.domain.interfaces.repositories import (
    EventRepository,
    ReservationRepository,
    SeatRepository,
)
from src.domain.states.seat_state import SeatStatus


class GetEventSeatMapUseCase:
    """Returns event metadata and all seats sorted by (section, row, number)."""

    def __init__(
        self,
        *,
        event_repository: EventRepository,
        seat_repository: SeatRepository,
        reservation_repository: ReservationRepository,
        clock: Clock,
    ) -> None:
        self._event_repository = event_repository
        self._seat_repository = seat_repository
        self._reservation_repository = reservation_repository
        self._clock = clock

    def execute(self, event_id: UUID) -> EventSeatMapDTO:
        event = self._event_repository.get_by_id(event_id)
        if event is None or event.status == EventStatus.DRAFT:
            raise EntityNotFoundError(f"Event '{event_id}' not found.")

        seats = sorted(
            self._seat_repository.list_by_event(event_id),
            key=lambda s: (s.code.section, s.code.row, s.code.number),
        )
        available_count = sum(1 for seat in seats if seat.status == SeatStatus.AVAILABLE.value)

        summary = EventSummaryDTO(
            id=event.id,
            title=event.title,
            description=event.description,
            venue=event.venue,
            starts_at=event.starts_at,
            sale_starts_at=event.sale_starts_at,
            organizer_id=event.organizer_id,
            status=event.status.value,
            created_at=event.created_at,
            total_seats=len(seats),
            available_seats=available_count,
        )
        seat_items = tuple(
            SeatItemDTO(
                id=seat.id,
                code=str(seat.code),
                section=seat.code.section,
                row=seat.code.row,
                number=seat.code.number,
                price_cents=seat.price.amount_cents,
                currency=seat.price.currency,
                status=seat.status,
            )
            for seat in seats
        )
        return EventSeatMapDTO(event=summary, seats=seat_items)
