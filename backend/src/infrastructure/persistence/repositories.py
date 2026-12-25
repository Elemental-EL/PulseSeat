"""Django ORM concrete repository, idempotency, and audit adapters."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from datetime import datetime
from uuid import UUID, uuid4

from django.db import connection, transaction
from django.db.models import Count, Q
from django.utils import timezone

from src.domain.entities.event import Event, EventStatus
from src.domain.entities.order import Order, OrderStatus
from src.domain.entities.reservation import Reservation, ReservationStatus
from src.domain.entities.seat import Seat
from src.domain.exceptions import SeatUnavailableError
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
from src.domain.states.seat_state import SeatStatus, state_from_name
from src.domain.value_objects.money import Money
from src.domain.value_objects.payment import PaymentProvider
from src.domain.value_objects.seat_code import SeatCode
from src.domain.value_objects.ticket_code import TicketCode
from src.infrastructure.persistence.models import (
    AuditLogModel,
    EventModel,
    IdempotencyKeyModel,
    OrderModel,
    ReservationModel,
    SeatModel,
)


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


def _to_order_entity(model: OrderModel) -> Order:
    return Order(
        id=model.id,
        reservation_id=model.reservation_id,
        event_id=model.event_id,
        seat_id=model.seat_id,
        user_id=model.user_id,
        amount=Money(amount_cents=model.amount_cents, currency=model.currency),
        provider=PaymentProvider(model.provider),
        status=OrderStatus(model.status),
        transaction_id=model.transaction_id,
        ticket_code=TicketCode(model.ticket_code) if model.ticket_code else None,
        idempotency_key=model.idempotency_key,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def _safe_uuid(value: object, fallback: UUID) -> UUID:
    if isinstance(value, UUID):
        return value
    if isinstance(value, str):
        try:
            return UUID(value)
        except ValueError:
            return fallback
    return fallback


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

    def count_active_by_user_for_event(self, user_id: int, event_id: UUID, now: datetime) -> int:
        return int(
            ReservationModel.objects.filter(
                user_id=user_id,
                event_id=event_id,
                status=ReservationStatus.ACTIVE.value,
                expires_at__gte=now,
            ).count()
        )

    def list_expired_active(self, now: datetime, limit: int = 100) -> list[Reservation]:
        queryset = ReservationModel.objects.filter(
            status=ReservationStatus.ACTIVE.value,
            expires_at__lt=now,
        ).order_by("expires_at")[:limit]
        return [_to_reservation_entity(model) for model in queryset]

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


class DjangoOrderRepository(OrderRepository):
    """PostgreSQL/Django ORM adapter for OrderRepository."""

    def get_by_id(self, order_id: UUID) -> Order | None:
        model = OrderModel.objects.filter(id=order_id).first()
        return _to_order_entity(model) if model is not None else None

    def get_by_idempotency_key(self, idempotency_key: str, user_id: int) -> Order | None:
        model = (
            OrderModel.objects.filter(
                user_id=user_id,
                idempotency_key=idempotency_key,
            )
            .order_by("-created_at")
            .first()
        )
        return _to_order_entity(model) if model is not None else None

    def list_by_user(self, user_id: int) -> Sequence[Order]:
        queryset = OrderModel.objects.filter(user_id=user_id).order_by("-created_at", "id")
        return [_to_order_entity(model) for model in queryset]

    def list_by_event(self, event_id: UUID) -> Sequence[Order]:
        queryset = OrderModel.objects.filter(event_id=event_id).order_by("-created_at", "id")
        return [_to_order_entity(model) for model in queryset]

    def save(self, order: Order) -> None:
        ticket_value = str(order.ticket_code) if order.ticket_code is not None else None
        with transaction.atomic():
            updated = OrderModel.objects.filter(id=order.id).update(
                status=order.status.value,
                transaction_id=order.transaction_id,
                ticket_code=ticket_value,
                updated_at=order.updated_at,
            )
            if updated == 0:
                OrderModel.objects.create(
                    id=order.id,
                    reservation_id=order.reservation_id,
                    event_id=order.event_id,
                    seat_id=order.seat_id,
                    user_id=order.user_id,
                    amount_cents=order.amount.amount_cents,
                    currency=order.amount.currency,
                    provider=order.provider.value,
                    status=order.status.value,
                    transaction_id=order.transaction_id,
                    ticket_code=ticket_value,
                    idempotency_key=order.idempotency_key,
                )
                OrderModel.objects.filter(id=order.id).update(
                    created_at=order.created_at,
                    updated_at=order.updated_at,
                )


class DjangoIdempotencyStore(IdempotencyStore):
    """PostgreSQL/Django ORM adapter storing scoped (user_id, key) idempotency records."""

    def get(self, key: str, user_id: int) -> IdempotencyRecord | None:
        model = IdempotencyKeyModel.objects.filter(key=key, user_id=user_id).first()
        if model is None:
            return None
        return IdempotencyRecord(
            key=model.key,
            user_id=model.user_id,
            request_fingerprint=model.request_fingerprint,
            order_id=model.order_id,
            created_at=model.created_at,
        )

    def save(self, record: IdempotencyRecord) -> None:
        with transaction.atomic():
            model, created = IdempotencyKeyModel.objects.get_or_create(
                user_id=record.user_id,
                key=record.key,
                defaults={
                    "request_fingerprint": record.request_fingerprint,
                    "order_id": record.order_id,
                },
            )
            if created:
                IdempotencyKeyModel.objects.filter(id=model.id).update(created_at=record.created_at)


class DjangoAuditWriter(AuditWriter):
    """Persists audit events to AuditLogModel and PostgreSQL partitioned audit table."""

    def record(
        self,
        event_type: str,
        actor_id: int | None,
        aggregate_id: str,
        payload: dict[str, object],
        created_at: datetime,
    ) -> None:
        entry_id = uuid4()
        zero_uuid = UUID(int=0)
        agg_uuid = _safe_uuid(aggregate_id, zero_uuid)

        with transaction.atomic():
            AuditLogModel.objects.create(
                id=entry_id,
                event_type=event_type,
                aggregate_id=agg_uuid,
                actor_user_id=actor_id,
                payload=payload,
            )
            AuditLogModel.objects.filter(id=entry_id).update(created_at=created_at)

            if connection.vendor == "postgresql":
                reservation_uuid = _safe_uuid(payload.get("reservation_id"), agg_uuid)
                event_uuid = _safe_uuid(payload.get("event_id"), agg_uuid)
                seat_uuid = _safe_uuid(payload.get("seat_id"), zero_uuid)
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO reservation_audit_events (
                            id, created_at, event_type, reservation_id,
                            event_id, seat_id, actor_user_id, payload
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                        """,
                        [
                            str(entry_id),
                            created_at,
                            event_type,
                            str(reservation_uuid),
                            str(event_uuid),
                            str(seat_uuid),
                            actor_id,
                            json.dumps(payload),
                        ],
                    )
