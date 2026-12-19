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

    @staticmethod
    def consultation_requested(payload):
        receptionists = db.query(
            "SELECT user_id FROM users WHERE role = 'receptionist' AND is_active = 1"
        )
        message = (
            f"Online consultation requested for appointment #{payload['appointment_id']}."
        )
        for row in receptionists:
            db.execute(
                "INSERT INTO notifications (user_id,type,message) VALUES (?,?,?)",
                (row.user_id, "consultation_requested", message),
            )

    @staticmethod
    def meeting_link_set(payload):
        message = (
            f"Meeting link for appointment #{payload['appointment_id']}: "
            f"{payload['meeting_link']}"
        )
        for uid in (payload["patient_id"], payload["doctor_id"]):
            db.execute(
                "INSERT INTO notifications (user_id,type,message) VALUES (?,?,?)",
                (uid, "meeting_link_set", message),
            )