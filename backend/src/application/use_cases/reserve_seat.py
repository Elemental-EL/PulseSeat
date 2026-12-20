"""ReserveSeatUseCase scaffold demonstrating strict Constructor Injection (DIP)."""

from __future__ import annotations

from src.application.dtos.reservation import ReserveSeatInputDTO, ReserveSeatOutputDTO
from src.domain.interfaces.event_bus import EventBus
from src.domain.interfaces.lock_manager import DistributedLockManager
from src.domain.interfaces.repositories import ReservationRepository, SeatRepository


class ReserveSeatUseCase:
    """Application interactor coordinating distributed seat locking and hold persistence."""

    def __init__(
        self,
        *,
        seat_repository: SeatRepository,
        reservation_repository: ReservationRepository,
        lock_manager: DistributedLockManager,
        event_bus: EventBus,
    ) -> None:
        self._seat_repository = seat_repository
        self._reservation_repository = reservation_repository
        self._lock_manager = lock_manager
        self._event_bus = event_bus

    def execute(self, command: ReserveSeatInputDTO) -> ReserveSeatOutputDTO:
        """Scaffold placeholder — concrete business logic deferred to implementation phase."""
        raise NotImplementedError(
            f"ReserveSeatUseCase.execute is a scaffold stub (event_id={command.event_id})."
        )
