class SlotUnavailableError(Exception):
    pass


class InvalidStateError(Exception):
    pass


class AppointmentAccessError(PermissionError):
    pass


class MedicalHistoryAccessError(Exception):
    pass


class ConsultationError(Exception):
    pass


class InvalidResetTokenError(Exception):
    pass