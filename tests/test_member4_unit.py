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
def test_scheduled_can_complete():
    assert isinstance(ScheduledState().complete(), CompletedState)


def test_scheduled_can_mark_no_show():
    assert isinstance(ScheduledState().no_show(), NoShowState)


@pytest.mark.parametrize(
    "state",
    [CompletedState(), CancelledState(), NoShowState()],
)
def test_final_states_cannot_complete(state):
    with pytest.raises(InvalidStateError):
        state.complete()


@pytest.mark.parametrize(
    "state",
    [CompletedState(), CancelledState(), NoShowState()],
)
def test_final_states_cannot_mark_no_show(state):
    with pytest.raises(InvalidStateError):
        state.no_show()


def test_appointment_access_error_is_permission_error():
    from models.errors import AppointmentAccessError

    assert issubclass(AppointmentAccessError, PermissionError)