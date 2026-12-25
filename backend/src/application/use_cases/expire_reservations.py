"""ExpireStaleReservationsUseCase reclaiming overdue ACTIVE holds safely."""

from __future__ import annotations

from src.domain.entities.reservation import ReservationStatus
from src.domain.events import ReservationExpiredEvent
from src.domain.exceptions import InvalidSeatTransitionError, SeatUnavailableError
from src.domain.interfaces.clock import Clock
from src.domain.interfaces.event_bus import EventBus
from src.domain.interfaces.lock_manager import LockManager
from src.domain.interfaces.repositories import ReservationRepository, SeatRepository
from src.domain.states.seat_state import SeatStatus


class ExpireStaleReservationsUseCase:
    """Batch-reclaims overdue ACTIVE reservations and returns their seats to AVAILABLE."""

    def __init__(
        self,
        *,
        reservation_repository: ReservationRepository,
        seat_repository: SeatRepository,
        lock_manager: LockManager,
        clock: Clock,
        event_bus: EventBus,
        lock_ttl_seconds: int = 10,
    ) -> None:
        self._reservation_repository = reservation_repository
        self._seat_repository = seat_repository
        self._lock_manager = lock_manager
        self._clock = clock
        self._event_bus = event_bus
        self._lock_ttl_seconds = lock_ttl_seconds

    def execute(self, *, batch_limit: int = 100) -> int:
        now = self._clock.now()
        overdue = self._reservation_repository.list_expired_active(now, limit=batch_limit)
        reclaimed = 0

        for candidate in overdue:
            lock_key = f"lock:seat:{candidate.event_id}:{candidate.seat_id}"
            token = self._lock_manager.acquire(lock_key, self._lock_ttl_seconds)
            if token is None:
                continue

            try:
                reservation = self._reservation_repository.get_by_id(candidate.id)
                if (
                    reservation is None
                    or reservation.status != ReservationStatus.ACTIVE
                    or not reservation.is_expired(now)
                ):
                    continue

                reservation.expire()
                self._reservation_repository.save(reservation)

                seat = self._seat_repository.get_by_id(reservation.seat_id)
                if seat is not None and seat.status == SeatStatus.HELD.value:
                    try:
                        seat.release()
                        self._seat_repository.save(seat)
                    except (InvalidSeatTransitionError, SeatUnavailableError):
                        pass

                self._event_bus.publish(
                    ReservationExpiredEvent(
                        occurred_at=now,
                        reservation_id=reservation.id,
                        event_id=reservation.event_id,
                        seat_id=reservation.seat_id,
                        user_id=reservation.user_id,
                    )
                )
                reclaimed += 1
            finally:
                self._lock_manager.release(lock_key, token)

        return reclaimed
