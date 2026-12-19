from models.activity_logger import ActivityLogger
from models.events import EventPublisher
from models.notification_service import NotificationService


EventPublisher.subscribe(
    "appointment_booked", NotificationService.appointment_booked
)
EventPublisher.subscribe(
    "appointment_booked",
    lambda p: ActivityLogger.log(
        p["patient_id"],
        "appointment_booked",
        f"Appointment #{p['appointment_id']} booked ({p['type']})",
    ),
)

EventPublisher.subscribe(
    "appointment_cancelled", NotificationService.appointment_cancelled
)

EventPublisher.subscribe(
    "appointment_cancelled",
    lambda p: ActivityLogger.log(
        p["actor_id"],
        "appointment_cancelled",
        f"Appointment #{p['appointment_id']} cancelled ({p['actor_role']})",
    ),
)

EventPublisher.subscribe(
    "follow_up_scheduled", NotificationService.follow_up_scheduled
)
EventPublisher.subscribe(
    "follow_up_reported", NotificationService.follow_up_reported
)
EventPublisher.subscribe(
    "follow_up_reviewed", NotificationService.follow_up_reviewed
)

EventPublisher.subscribe(
    "follow_up_scheduled",
    lambda p: ActivityLogger.log(
        p["doctor_id"],
        "follow_up_scheduled",
        f"Follow-up #{p['follow_up_id']} scheduled",
    ),
)
EventPublisher.subscribe(
    "follow_up_reported",
    lambda p: ActivityLogger.log(
        p["patient_id"],
        "follow_up_reported",
        f"Report submitted for follow-up #{p['follow_up_id']}",
    ),
)
EventPublisher.subscribe(
    "follow_up_reviewed",
    lambda p: ActivityLogger.log(
        p["doctor_id"],
        "follow_up_reviewed",
        f"Follow-up #{p['follow_up_id']} reviewed",
    ),
)

EventPublisher.subscribe(
    "appointment_rescheduled", NotificationService.appointment_rescheduled
)
EventPublisher.subscribe(
    "appointment_rescheduled",
    lambda p: ActivityLogger.log(
        p["actor_id"],
        "appointment_rescheduled",
        f"Appointment #{p['appointment_id']} rescheduled to {p['new_start']:%Y-%m-%d %H:%M}",
    ),
)

EventPublisher.subscribe(
    "consultation_requested", NotificationService.consultation_requested
)
EventPublisher.subscribe(
    "consultation_requested",
    lambda p: ActivityLogger.log(
        p["patient_id"],
        "consultation_requested",
        f"Requested online consultation for appointment #{p['appointment_id']}",
    ),
)

EventPublisher.subscribe(
    "meeting_link_set", NotificationService.meeting_link_set
)
EventPublisher.subscribe(
    "meeting_link_set",
    lambda p: ActivityLogger.log(
        p["actor_id"],
        "meeting_link_set",
        f"Generated meeting link for request #{p['request_id']} (appointment #{p['appointment_id']})",
    ),
)

EventPublisher.subscribe(
    "prescription_issued", NotificationService.prescription_issued
)
EventPublisher.subscribe(
    "prescription_issued",
    lambda p: ActivityLogger.log(
        p["doctor_id"],
        "prescription_issued",
        f"Prescription #{p['prescription_id']} issued for appointment #{p['appointment_id']}",
    ),
)