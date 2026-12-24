"""Use cases for listing published events and retrieving event summary details."""

from __future__ import annotations

from uuid import UUID

from src.application.dtos.events import EventSummaryDTO
from src.domain.entities.event import Event, EventStatus
from src.domain.exceptions import EntityNotFoundError
from src.domain.interfaces.repositories import (
    EventRepository,
    SeatAvailabilityCounts,
    SeatRepository,
)


def _to_summary_dto(event: Event, counts: SeatAvailabilityCounts) -> EventSummaryDTO:
    return EventSummaryDTO(
        id=event.id,
        title=event.title,
        description=event.description,
        venue=event.venue,
        starts_at=event.starts_at,
        sale_starts_at=event.sale_starts_at,
        organizer_id=event.organizer_id,
        status=event.status.value,
        created_at=event.created_at,
        total_seats=counts.total_seats,
        available_seats=counts.available_seats,
    )


class ListEventsUseCase:
    """Returns published events paired with batch-aggregated seat availability counts."""

    def __init__(
        self,
        *,
        event_repository: EventRepository,
        seat_repository: SeatRepository,
    ) -> None:
        self._event_repository = event_repository
        self._seat_repository = seat_repository

    def execute(self) -> list[EventSummaryDTO]:
        events = self._event_repository.list_published()
        if not events:
            return []
        counts_map = self._seat_repository.count_availability_by_events([e.id for e in events])
        empty_counts = SeatAvailabilityCounts(total_seats=0, available_seats=0)
        return [_to_summary_dto(event, counts_map.get(event.id, empty_counts)) for event in events]


class GetEventDetailUseCase:
    """Returns a single published/non-draft event summary with seat counts."""

    def __init__(
        self,
        *,
        event_repository: EventRepository,
        seat_repository: SeatRepository,
    ) -> None:
        self._event_repository = event_repository
        self._seat_repository = seat_repository

    def execute(self, event_id: UUID) -> EventSummaryDTO:
        event = self._event_repository.get_by_id(event_id)
        if event is None or event.status == EventStatus.DRAFT:
            raise EntityNotFoundError(f"Event '{event_id}' not found.")
        counts_map = self._seat_repository.count_availability_by_events([event.id])
        counts = counts_map.get(event.id, SeatAvailabilityCounts(total_seats=0, available_seats=0))
        return _to_summary_dto(event, counts)
