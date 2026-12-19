import pytest

from models.appointment_state import (
    ScheduledState,
    CompletedState,
    CancelledState,
    NoShowState,
    state_for,
)
from models.errors import InvalidStateError


def test_scheduled_can_cancel():
    assert isinstance(ScheduledState().cancel(), CancelledState)


@pytest.mark.parametrize(
    "state",
    [CompletedState(), CancelledState(), NoShowState()],
)
def test_other_states_cannot_cancel(state):
    with pytest.raises(InvalidStateError):
        state.cancel()


@pytest.mark.parametrize(
    "status, expected",
    [
        ("Scheduled", ScheduledState),
        ("Completed", CompletedState),
        ("Cancelled", CancelledState),
        ("No-Show", NoShowState),
    ],
)
def test_state_for_valid_statuses(status, expected):
    assert isinstance(state_for(status), expected)


def test_state_for_invalid_status():
    with pytest.raises(InvalidStateError):
        state_for("Unknown")


def test_completed_cannot_cancel():
    with pytest.raises(InvalidStateError):
        state_for("Completed").cancel()


def test_no_show_cannot_cancel():
    with pytest.raises(InvalidStateError):
        state_for("No-Show").cancel()