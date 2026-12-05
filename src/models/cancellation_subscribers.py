from models.activity_logger import ActivityLogger
from models.events import EventPublisher
from models.notification_service import NotificationService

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
