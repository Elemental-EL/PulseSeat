"""ReserveSeatUseCase coordinating locking, expiry reclamation, and state transitions."""

from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

from src.application.dtos.reservation import ReservationDTO, ReserveSeatInputDTO
from src.domain.entities.reservation import Reservation, ReservationStatus
from src.domain.events import SeatHeldEvent
from src.domain.exceptions import (
    EntityNotFoundError,
    ReservationLimitExceededError,
    SeatAlreadyLockedError,
    ValidationError,
)
from src.domain.interfaces.clock import Clock
from src.domain.interfaces.event_bus import EventBus
from src.domain.interfaces.lock_manager import LockManager
from src.domain.interfaces.repositories import (
    EventRepository,
    ReservationRepository,
    SeatRepository,
)
from src.domain.states.seat_state import SeatStatus


class ReserveSeatUseCase:
    """Concurrency-safe use case placing a temporary hold on an available seat."""

    def __init__(
        self,
        *,
        event_repository: EventRepository,
        seat_repository: SeatRepository,
        reservation_repository: ReservationRepository,
        lock_manager: LockManager,
        clock: Clock,
        event_bus: EventBus,
        lock_ttl_seconds: int = 10,
        max_active_holds_per_event: int = 4,
    ) -> None:
        self._event_repository = event_repository
        self._seat_repository = seat_repository
        self._reservation_repository = reservation_repository
        self._lock_manager = lock_manager
        self._clock = clock
        self._event_bus = event_bus
        self._lock_ttl_seconds = lock_ttl_seconds
        self._max_active_holds_per_event = max_active_holds_per_event

    def execute(self, command: ReserveSeatInputDTO) -> ReservationDTO:
        """Acquire exclusive lock, reclaim expired hold if needed, hold seat, and emit event."""
        if (
            not isinstance(command.hold_ttl_seconds, int)
            or isinstance(command.hold_ttl_seconds, bool)
            or command.hold_ttl_seconds <= 0
        ):
            raise ValidationError("hold_ttl_seconds must be a positive integer.")

        lock_key = f"lock:seat:{command.event_id}:{command.seat_id}"
        token = self._lock_manager.acquire(lock_key, self._lock_ttl_seconds)
        if token is None:
            raise SeatAlreadyLockedError(
                "Seat is currently locked by another reservation request. Please retry."
            )

        try:
            now = self._clock.now()
            event = self._event_repository.get_by_id(command.event_id)
            if event is None:
                raise EntityNotFoundError(f"Event '{command.event_id}' not found.")
            event.ensure_reservable(now)

            seat = self._seat_repository.get_by_id(command.seat_id)
            if seat is None or seat.event_id != event.id:
                raise EntityNotFoundError(
                    f"Seat '{command.seat_id}' not found for event '{event.id}'."
                )

            active_reservation = self._reservation_repository.get_active_for_seat(seat.id)
            if active_reservation is not None and active_reservation.is_expired(now):
                active_reservation.expire()
                self._reservation_repository.save(active_reservation)
                if seat.status == SeatStatus.HELD.value:
                    seat.release()
                    self._seat_repository.save(seat)

            active_count = self._reservation_repository.count_active_by_user_for_event(
                command.user_id, event.id, now
            )
            if active_count >= self._max_active_holds_per_event:
                raise ReservationLimitExceededError(
                    f"Maximum of {self._max_active_holds_per_event} active seat reservations "
                    "per event exceeded."
                )

            seat.hold()
            expires_at = now + timedelta(seconds=command.hold_ttl_seconds)
            reservation = Reservation(
                id=uuid4(),
                event_id=event.id,
                seat_id=seat.id,
                user_id=command.user_id,
                status=ReservationStatus.ACTIVE,
                expires_at=expires_at,
                created_at=now,
            )

            # Save seat first so optimistic version check guards against stale concurrent writes.
            self._seat_repository.save(seat)
            self._reservation_repository.save(reservation)

            self._event_bus.publish(
                SeatHeldEvent(
                    occurred_at=now,
                    reservation_id=reservation.id,
                    event_id=event.id,
                    seat_id=seat.id,
                    seat_code=str(seat.code),
                    user_id=command.user_id,
                    expires_at=expires_at,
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
