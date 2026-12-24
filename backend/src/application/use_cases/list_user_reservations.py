"""ListUserReservationsUseCase returning a user's holds and expiring overdue active ones."""

from __future__ import annotations

from src.application.dtos.reservation import ReservationDTO
from src.domain.entities.reservation import ReservationStatus
from src.domain.exceptions import InvalidSeatTransitionError, SeatUnavailableError
from src.domain.interfaces.clock import Clock
from src.domain.interfaces.repositories import ReservationRepository, SeatRepository
from src.domain.states.seat_state import SeatStatus


class ListUserReservationsUseCase:
    """Lists all reservations owned by a user, transitioning overdue ACTIVE holds to EXPIRED."""

    def __init__(
        self,
        *,
        reservation_repository: ReservationRepository,
        seat_repository: SeatRepository,
        clock: Clock,
    ) -> None:
        self._reservation_repository = reservation_repository
        self._seat_repository = seat_repository
        self._clock = clock

    def execute(self, *, user_id: int) -> list[ReservationDTO]:
        now = self._clock.now()
        reservations = self._reservation_repository.list_by_user(user_id)
        results: list[ReservationDTO] = []

        for reservation in reservations:
            if reservation.status == ReservationStatus.ACTIVE and reservation.is_expired(now):
                reservation.expire()
                self._reservation_repository.save(reservation)
                if self._reservation_repository.get_active_for_seat(reservation.seat_id) is None:
                    seat = self._seat_repository.get_by_id(reservation.seat_id)
                    if seat is not None and seat.status == SeatStatus.HELD.value:
                        try:
                            seat.release()
                            self._seat_repository.save(seat)
                        except (InvalidSeatTransitionError, SeatUnavailableError):
                            # Another concurrent worker reclaimed or mutated the seat first.
                            pass

            results.append(
                ReservationDTO(
                    id=reservation.id,
                    event_id=reservation.event_id,
                    seat_id=reservation.seat_id,
                    user_id=reservation.user_id,
                    status=reservation.status.value,
                    expires_at=reservation.expires_at,
                    created_at=reservation.created_at,
                )
            )
        return results
