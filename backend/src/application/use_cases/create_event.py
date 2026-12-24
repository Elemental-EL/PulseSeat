"""Use case for creating an event and generating bulk seat inventory."""

from __future__ import annotations

from uuid import uuid4

from src.application.dtos.events import CreateEventInputDTO, EventSummaryDTO
from src.domain.entities.event import Event
from src.domain.entities.seat import Seat
from src.domain.events import EventCreatedEvent
from src.domain.exceptions import PermissionDeniedError, ValidationError
from src.domain.interfaces.clock import Clock
from src.domain.interfaces.event_bus import EventBus
from src.domain.interfaces.repositories import EventRepository, SeatRepository
from src.domain.value_objects.money import Money
from src.domain.value_objects.role import UserRole
from src.domain.value_objects.seat_code import SeatCode

_ALLOWED_CREATOR_ROLES: frozenset[UserRole] = frozenset({UserRole.ORGANIZER, UserRole.ADMIN})


class CreateEventWithSeatsUseCase:
    """Validates organizer role and tier specs, persists event + seats, emits domain event."""

    def __init__(
        self,
        *,
        event_repository: EventRepository,
        seat_repository: SeatRepository,
        clock: Clock,
        event_bus: EventBus,
    ) -> None:
        self._event_repository = event_repository
        self._seat_repository = seat_repository
        self._clock = clock
        self._event_bus = event_bus

    def execute(self, command: CreateEventInputDTO) -> EventSummaryDTO:
        """Create an event and all requested seats atomically via repository ports."""
        if command.actor_role not in _ALLOWED_CREATOR_ROLES:
            raise PermissionDeniedError("Only organizers or admins can create events.")

        if not command.tiers:
            raise ValidationError("At least one seat tier specification is required.")

        now = self._clock.now()
        event = Event(
            id=uuid4(),
            title=command.title.strip(),
            description=command.description,
            venue=command.venue.strip(),
            starts_at=command.starts_at,
            sale_starts_at=command.sale_starts_at,
            organizer_id=command.organizer_id,
            status=command.status,
            created_at=now,
        )

        seats: list[Seat] = []
        seen_codes: set[SeatCode] = set()
        for tier in command.tiers:
            if not tier.rows:
                raise ValidationError(f"Tier '{tier.section}' must define at least one row.")
            if (
                not isinstance(tier.seats_per_row, int)
                or isinstance(tier.seats_per_row, bool)
                or not (1 <= tier.seats_per_row <= 500)
            ):
                raise ValidationError("seats_per_row must be an integer between 1 and 500.")

            price = Money(amount_cents=tier.price_cents, currency=tier.currency.strip().upper())
            normalized_section = tier.section.strip().upper()
            for raw_row in tier.rows:
                normalized_row = raw_row.strip().upper()
                for seat_number in range(1, tier.seats_per_row + 1):
                    code = SeatCode(
                        section=normalized_section,
                        row=normalized_row,
                        number=seat_number,
                    )
                    if code in seen_codes:
                        raise ValidationError(f"Duplicate seat code in tier specs: {code}.")
                    seen_codes.add(code)
                    seats.append(
                        Seat(
                            id=uuid4(),
                            event_id=event.id,
                            code=code,
                            price=price,
                        )
                    )

        self._event_repository.save(event)
        self._seat_repository.bulk_create(seats)

        self._event_bus.publish(
            EventCreatedEvent(
                occurred_at=now,
                event_id=event.id,
                organizer_id=event.organizer_id,
                title=event.title,
                seat_count=len(seats),
            )
        )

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
            total_seats=len(seats),
            available_seats=len(seats),
        )
