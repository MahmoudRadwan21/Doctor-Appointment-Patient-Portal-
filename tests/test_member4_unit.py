import pytest
from models.appointment_state import (
    ScheduledState,
    CompletedState,
    CancelledState,
    NoShowState,
    CancelledState,
)
from models.errors import InvalidStateError


def test_scheduled_can_cancel():
    assert isinstance(ScheduledState().cancel(), CancelledState)


@pytest.mark.parametrize("state", [CompletedState(), CancelledState(), NoShowState()])
def test_other_states_cannot_cancel(state):
    with pytest.raises(InvalidStateError):
        state.cancel()
