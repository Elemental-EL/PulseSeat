"""Django ORM concrete repository adapters with explicit entity mappers."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from uuid import UUID

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from src.domain.entities.event import Event, EventStatus
from src.domain.entities.reservation import Reservation, ReservationStatus
from src.domain.entities.seat import Seat
from src.domain.exceptions import SeatUnavailableError
from src.domain.interfaces.repositories import (
    EventRepository,
    ReservationRepository,
    SeatAvailabilityCounts,
    SeatRepository,
)
from src.domain.states.seat_state import SeatStatus, state_from_name
from src.domain.value_objects.money import Money
from src.domain.value_objects.seat_code import SeatCode
from src.infrastructure.persistence.models import EventModel, ReservationModel, SeatModel


def _to_event_entity(model: EventModel) -> Event:
    return Event(
        id=model.id,
        title=model.title,
        description=model.description,
        venue=model.venue,
        starts_at=model.starts_at,
        sale_starts_at=model.sale_starts_at,
        organizer_id=model.organizer_id,
        status=EventStatus(model.status),
        created_at=model.created_at,
    )


def _to_seat_entity(model: SeatModel) -> Seat:
    return Seat(
        id=model.id,
        event_id=model.event_id,
        code=SeatCode(section=model.section, row=model.row, number=model.number),
        price=Money(amount_cents=model.price_cents, currency=model.currency),
        state=state_from_name(model.status),
        version=model.version,
    )


def _to_reservation_entity(model: ReservationModel) -> Reservation:
    return Reservation(
        id=model.id,
        event_id=model.event_id,
        seat_id=model.seat_id,
        user_id=model.user_id,
        status=ReservationStatus(model.status),
        expires_at=model.expires_at,
        created_at=model.created_at,
    )


class DjangoEventRepository(EventRepository):
    """PostgreSQL/Django ORM adapter for EventRepository."""

    def get_by_id(self, event_id: UUID) -> Event | None:
        model = EventModel.objects.filter(id=event_id).first()
        return _to_event_entity(model) if model is not None else None

    def list_published(self) -> Sequence[Event]:
        queryset = EventModel.objects.filter(status=EventStatus.PUBLISHED.value).order_by(
            "starts_at", "id"
        )
        return [_to_event_entity(model) for model in queryset]

    def save(self, event: Event) -> None:
        with transaction.atomic():
            _, created = EventModel.objects.update_or_create(
                id=event.id,
                defaults={
                    "title": event.title,
                    "description": event.description,
                    "venue": event.venue,
                    "starts_at": event.starts_at,
                    "sale_starts_at": event.sale_starts_at,
                    "organizer_id": event.organizer_id,
                    "status": event.status.value,
                },
            )
            if created:
                # Preserve deterministic domain Clock timestamp over auto_now_add.
                EventModel.objects.filter(id=event.id).update(created_at=event.created_at)


class DjangoSeatRepository(SeatRepository):
    """PostgreSQL/Django ORM adapter for SeatRepository with optimistic locking."""

    def get_by_id(self, seat_id: UUID) -> Seat | None:
        model = SeatModel.objects.filter(id=seat_id).first()
        return _to_seat_entity(model) if model is not None else None

    def list_by_event(self, event_id: UUID) -> Sequence[Seat]:
        queryset = SeatModel.objects.filter(event_id=event_id).order_by("section", "row", "number")
        return [_to_seat_entity(model) for model in queryset]

    def count_availability_by_events(
        self, event_ids: Sequence[UUID]
    ) -> Mapping[UUID, SeatAvailabilityCounts]:
        if not event_ids:
            return {}
        rows = (
            SeatModel.objects.filter(event_id__in=event_ids)
            .values("event_id")
            .annotate(
                total=Count("id"),
                available=Count("id", filter=Q(status=SeatStatus.AVAILABLE.value)),
            )
        )
        counts: dict[UUID, SeatAvailabilityCounts] = {
            event_id: SeatAvailabilityCounts(total_seats=0, available_seats=0)
            for event_id in event_ids
        }
        for row in rows:
            counts[row["event_id"]] = SeatAvailabilityCounts(
                total_seats=int(row["total"]),
                available_seats=int(row["available"]),
            )
        return counts

    def bulk_create(self, seats: Sequence[Seat]) -> None:
        if not seats:
            return
        models = [
            SeatModel(
                id=seat.id,
                event_id=seat.event_id,
                section=seat.code.section,
                row=seat.code.row,
                number=seat.code.number,
                price_cents=seat.price.amount_cents,
                currency=seat.price.currency,
                status=seat.state.name,
                version=seat.version,
            )
            for seat in seats
        ]
        with transaction.atomic():
            SeatModel.objects.bulk_create(models, batch_size=500)

    def save(self, seat: Seat) -> None:
        with transaction.atomic():
            # Optimistic concurrency guard: only commit if DB version matches loaded version.
            updated = SeatModel.objects.filter(id=seat.id, version=seat.version).update(
                status=seat.state.name,
                price_cents=seat.price.amount_cents,
                currency=seat.price.currency,
                version=seat.version + 1,
                updated_at=timezone.now(),
            )
            if updated == 0:
                raise SeatUnavailableError(
                    f"Concurrent modification detected for seat '{seat.id}'."
                )
            seat.version += 1


class DjangoReservationRepository(ReservationRepository):
    """PostgreSQL/Django ORM adapter for ReservationRepository."""

    def get_by_id(self, reservation_id: UUID) -> Reservation | None:
        model = ReservationModel.objects.filter(id=reservation_id).first()
        return _to_reservation_entity(model) if model is not None else None

    def list_by_user(self, user_id: int) -> Sequence[Reservation]:
        queryset = ReservationModel.objects.filter(user_id=user_id).order_by("-created_at", "id")
        return [_to_reservation_entity(model) for model in queryset]

    def get_active_for_seat(self, seat_id: UUID) -> Reservation | None:
        model = (
            ReservationModel.objects.filter(
                seat_id=seat_id,
                status=ReservationStatus.ACTIVE.value,
            )
            .order_by("-created_at")
            .first()
        )
        return _to_reservation_entity(model) if model is not None else None

    def save(self, reservation: Reservation) -> None:
        with transaction.atomic():
            updated = ReservationModel.objects.filter(id=reservation.id).update(
                status=reservation.status.value,
                expires_at=reservation.expires_at,
                updated_at=timezone.now(),
            )
            if updated == 0:
                ReservationModel.objects.create(
                    id=reservation.id,
                    event_id=reservation.event_id,
                    seat_id=reservation.seat_id,
                    user_id=reservation.user_id,
                    status=reservation.status.value,
                    expires_at=reservation.expires_at,
                )
                ReservationModel.objects.filter(id=reservation.id).update(
                    created_at=reservation.created_at
                )
