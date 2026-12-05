from models import db


class NotificationService:
    @staticmethod
    def appointment_cancelled(payload):
        message = f"Appointment #{payload['appointment_id']} has been cancelled."
        for uid in (payload["patient_id"], payload["doctor_id"]):
            db.execute(
                "INSERT INTO notifications (user_id,type,message) VALUES (?,?,?)",
                (uid, "appointment_cancelled", message),
            )
