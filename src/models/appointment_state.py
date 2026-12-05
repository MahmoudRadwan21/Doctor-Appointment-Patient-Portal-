from models.errors import InvalidStateError


class AppointmentState:
    def cancel(self):
        raise InvalidStateError("Only scheduled appointments can be cancelled.")


class ScheduledState(AppointmentState):
    def cancel(self):
        return CancelledState()


class CompletedState(AppointmentState):
    pass


class CancelledState(AppointmentState):
    pass


class NoShowState(AppointmentState):
    pass


def state_for(status):
    states = {
        "Scheduled": ScheduledState,
        "Completed": CompletedState,
        "Cancelled": CancelledState,
        "No-Show": NoShowState,
    }
    try:
        return states[status]()
    except KeyError as e:
        raise InvalidStateError("Unknown appointment status.") from e
