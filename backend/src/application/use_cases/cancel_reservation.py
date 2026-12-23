"""CancelReservationUseCase releasing an active seat hold under distributed locking."""

from __future__ import annotations

from src.application.dtos.reservation import CancelReservationInputDTO, ReservationDTO
from src.domain.entities.reservation import ReservationStatus
from src.domain.events import ReservationCancelledEvent
from src.domain.exceptions import (
    EntityNotFoundError,
    PermissionDeniedError,
    ReservationExpiredError,
    SeatAlreadyLockedError,
)
from src.domain.interfaces.clock import Clock
from src.domain.interfaces.event_bus import EventBus
from src.domain.interfaces.lock_manager import LockManager
from src.domain.interfaces.repositories import ReservationRepository, SeatRepository
from src.domain.states.seat_state import SeatStatus
from src.domain.value_objects.role import UserRole


class CancelReservationUseCase:
    """Cancels an active reservation if owned by the actor (or admin) and releases the seat."""

    def __init__(
        self,
        *,
        seat_repository: SeatRepository,
        reservation_repository: ReservationRepository,
        lock_manager: LockManager,
        clock: Clock,
        event_bus: EventBus,
        lock_ttl_seconds: int = 10,
    ) -> None:
        self._seat_repository = seat_repository
        self._reservation_repository = reservation_repository
        self._lock_manager = lock_manager
        self._clock = clock
        self._event_bus = event_bus
        self._lock_ttl_seconds = lock_ttl_seconds

    def execute(self, command: CancelReservationInputDTO) -> ReservationDTO:
        initial = self._reservation_repository.get_by_id(command.reservation_id)
        if initial is None:
            raise EntityNotFoundError(f"Reservation '{command.reservation_id}' not found.")

        if initial.user_id != command.actor_user_id and command.actor_role != UserRole.ADMIN:
            raise PermissionDeniedError("Not authorized to cancel this reservation.")

        lock_key = f"lock:seat:{initial.event_id}:{initial.seat_id}"
        token = self._lock_manager.acquire(lock_key, self._lock_ttl_seconds)
        if token is None:
            raise SeatAlreadyLockedError(
                "Seat is currently locked by another request. Please retry."
            )

        try:
            now = self._clock.now()
            reservation = self._reservation_repository.get_by_id(command.reservation_id)
            if reservation is None:
                raise EntityNotFoundError(f"Reservation '{command.reservation_id}' not found.")

            if reservation.status == ReservationStatus.ACTIVE and reservation.is_expired(now):
                reservation.expire()
                self._reservation_repository.save(reservation)
                expired_seat = self._seat_repository.get_by_id(reservation.seat_id)
                if expired_seat is not None and expired_seat.status == SeatStatus.HELD.value:
                    expired_seat.release()
                    self._seat_repository.save(expired_seat)
                raise ReservationExpiredError("Cannot cancel an expired reservation.")

            reservation.cancel()
            seat = self._seat_repository.get_by_id(reservation.seat_id)
            if seat is None:
                raise EntityNotFoundError(f"Seat '{reservation.seat_id}' not found.")

            seat.release()
            self._seat_repository.save(seat)
            self._reservation_repository.save(reservation)

            self._event_bus.publish(
                ReservationCancelledEvent(
                    occurred_at=now,
                    reservation_id=reservation.id,
                    event_id=reservation.event_id,
                    seat_id=seat.id,
                    user_id=command.actor_user_id,
                )
            )

            return ReservationDTO(
                id=reservation.id,
                event_id=reservation.event_id,
                seat_id=reservation.seat_id,
                user_id=reservation.user_id,
                status=reservation.status.value,
                expires_at=reservation.expires_at,
                created_at=reservation.created_at,
            )
        finally:
            self._lock_manager.release(lock_key, token)
