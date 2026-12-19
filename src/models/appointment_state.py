
from models.errors import InvalidStateError


class AppointmentState:
    status = None

    def cancel(self):
        raise InvalidStateError("This appointment cannot be cancelled.")

    def complete(self):
        raise InvalidStateError("This appointment cannot be completed.")

    def no_show(self):
        raise InvalidStateError("This appointment cannot be marked as no-show.")


class ScheduledState(AppointmentState):
    status = "Scheduled"

    def cancel(self):
        return CancelledState()

    def complete(self):
        return CompletedState()

    def no_show(self):
        return NoShowState()


class CompletedState(AppointmentState):
    status = "Completed"


class CancelledState(AppointmentState):
    status = "Cancelled"


class NoShowState(AppointmentState):
    status = "No-Show"


def state_for(status):
    states = {
        "Scheduled": ScheduledState,
        "Completed": CompletedState,
        "Cancelled": CancelledState,
        "No-Show": NoShowState,
    }

    try:
        return states[status]()
    except KeyError as error:
        raise InvalidStateError("Unknown appointment status.") from error
