"""Exhaustive pure Python tests for the GoF SeatState machine and Seat delegation."""

from __future__ import annotations

from uuid import uuid4

import pytest

from src.domain.entities.seat import Seat
from src.domain.exceptions import InvalidSeatTransitionError, ValidationError
from src.domain.states.seat_state import (
    AvailableState,
    ConfirmedState,
    HeldState,
    RefundedState,
    SeatState,
    SeatStatus,
    state_from_name,
)
from src.domain.value_objects.money import Money
from src.domain.value_objects.seat_code import SeatCode


@pytest.mark.parametrize(
    ("initial", "action", "expected_status"),
    [
        (AvailableState(), "hold", SeatStatus.HELD.value),
        (HeldState(), "confirm", SeatStatus.CONFIRMED.value),
        (HeldState(), "release", SeatStatus.AVAILABLE.value),
        (ConfirmedState(), "refund", SeatStatus.REFUNDED.value),
    ],
)
def test_valid_transitions(initial: SeatState, action: str, expected_status: str) -> None:
    next_state = getattr(initial, action)()
    assert next_state.name == expected_status


@pytest.mark.parametrize(
    ("initial", "action"),
    [
        # From Available
        (AvailableState(), "confirm"),
        (AvailableState(), "release"),
        (AvailableState(), "refund"),
        # From Held
        (HeldState(), "hold"),
        (HeldState(), "refund"),
        # From Confirmed
        (ConfirmedState(), "hold"),
        (ConfirmedState(), "confirm"),
        (ConfirmedState(), "release"),
        # From Refunded (terminal)
        (RefundedState(), "hold"),
        (RefundedState(), "confirm"),
        (RefundedState(), "release"),
        (RefundedState(), "refund"),
    ],
)
def test_invalid_transitions_raise_typed_error(initial: SeatState, action: str) -> None:
    with pytest.raises(InvalidSeatTransitionError):
        getattr(initial, action)()


def test_seat_entity_delegates_lifecycle_to_state_object() -> None:
    seat = Seat(
        id=uuid4(),
        event_id=uuid4(),
        code=SeatCode("VIP", "A", 1),
        price=Money(15000, "USD"),
    )
    assert seat.status == "AVAILABLE"
    seat.hold()
    assert seat.status == "HELD"
    seat.release()
    assert seat.status == "AVAILABLE"
    seat.hold()
    seat.confirm()
    assert seat.status == "CONFIRMED"
    seat.refund()
    assert seat.status == "REFUNDED"
    with pytest.raises(InvalidSeatTransitionError):
        seat.hold()


def test_state_from_name_hydration_and_validation() -> None:
    assert isinstance(state_from_name("available"), AvailableState)
    assert isinstance(state_from_name(" HELD "), HeldState)
    assert isinstance(state_from_name("CONFIRMED"), ConfirmedState)
    assert isinstance(state_from_name("refunded"), RefundedState)

    with pytest.raises(ValidationError, match="Unknown seat state"):
        state_from_name("SOLD")
