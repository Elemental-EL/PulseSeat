"""Django ORM concrete repository adapter stubs."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from src.domain.entities.event import Event
from src.domain.entities.order import Order
from src.domain.entities.reservation import Reservation
from src.domain.entities.seat import Seat
from src.domain.interfaces.repositories import (
    EventRepository,
    OrderRepository,
    ReservationRepository,
    SeatRepository,
)


class DjangoEventRepository(EventRepository):
    """PostgreSQL/Django ORM adapter for EventRepository."""

    def get_by_id(self, event_id: UUID) -> Event | None:
        raise NotImplementedError(f"DjangoEventRepository.get_by_id stub ({event_id}).")

    def save(self, event: Event) -> None:
        raise NotImplementedError(f"DjangoEventRepository.save stub ({event.id}).")


class DjangoSeatRepository(SeatRepository):
    """PostgreSQL/Django ORM adapter for SeatRepository."""

    def get_by_id(self, event_id: UUID, seat_id: UUID) -> Seat | None:
        raise NotImplementedError(f"DjangoSeatRepository.get_by_id stub ({event_id}, {seat_id}).")

    def list_by_event(self, event_id: UUID) -> Sequence[Seat]:
        raise NotImplementedError(f"DjangoSeatRepository.list_by_event stub ({event_id}).")

    def save(self, seat: Seat) -> None:
        raise NotImplementedError(f"DjangoSeatRepository.save stub ({seat.id}).")


class DjangoReservationRepository(ReservationRepository):
    """PostgreSQL/Django ORM adapter for ReservationRepository."""

    def get_by_id(self, reservation_id: UUID) -> Reservation | None:
        raise NotImplementedError(f"DjangoReservationRepository.get_by_id stub ({reservation_id}).")

    def save(self, reservation: Reservation) -> None:
        raise NotImplementedError(f"DjangoReservationRepository.save stub ({reservation.id}).")


class DjangoOrderRepository(OrderRepository):
    """PostgreSQL/Django ORM adapter for OrderRepository."""

    def get_by_id(self, order_id: UUID) -> Order | None:
        raise NotImplementedError(f"DjangoOrderRepository.get_by_id stub ({order_id}).")

    def save(self, order: Order) -> None:
        raise NotImplementedError(f"DjangoOrderRepository.save stub ({order.id}).")
