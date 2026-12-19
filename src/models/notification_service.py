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

    @staticmethod
    def follow_up_scheduled(payload):
        db.execute(
            "INSERT INTO notifications (user_id,type,message) VALUES (?,?,?)",
            (
                payload["patient_id"],
                "follow_up_scheduled",
                f"Doctor scheduled follow-up #{payload['follow_up_id']}.",
            ),
        )

    @staticmethod
    def follow_up_reported(payload):
        db.execute(
            "INSERT INTO notifications (user_id,type,message) VALUES (?,?,?)",
            (
                payload["doctor_id"],
                "follow_up_reported",
                f"Patient submitted report for follow-up #{payload['follow_up_id']}.",
            ),
        )

    @staticmethod
    def follow_up_reviewed(payload):
        db.execute(
            "INSERT INTO notifications (user_id,type,message) VALUES (?,?,?)",
            (
                payload["patient_id"],
                "follow_up_reviewed",
                f"Doctor reviewed follow-up #{payload['follow_up_id']}.",
            ),
        )


    
    @staticmethod
    def appointment_rescheduled(payload):
        message = (
            f"Appointment #{payload['appointment_id']} was moved to "
            f"{payload['new_start']:%Y-%m-%d %H:%M}."
        )
        for uid in (payload["patient_id"], payload["doctor_id"]):
            db.execute(
                "INSERT INTO notifications (user_id,type,message) VALUES (?,?,?)",
                (uid, "appointment_rescheduled", message),
            )