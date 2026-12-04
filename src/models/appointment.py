from datetime import datetime

import pyodbc

from models import db
from models.errors import SlotUnavailableError
from models.slot import Slot


class Appointment:
    @staticmethod
    def book(patient_id, slot_id, appointment_type, reason=None):
        conn = db.get_connection()
        try:
            cursor = conn.cursor()
            slot = Slot.lock_for_booking(cursor, slot_id)
            if (slot is None or slot.status != "Available"
                    or slot.start_time <= datetime.now()):
                raise SlotUnavailableError("Slot is no longer available")

            Slot.mark_booked(cursor, slot_id)
            cursor.execute(
                "INSERT INTO appointments (patient_id, slot_id, type, reason) "
                "OUTPUT INSERTED.appointment_id VALUES (?, ?, ?, ?)",
                (patient_id, slot_id, appointment_type, reason))
            appointment_id = cursor.fetchone()[0]
            conn.commit()
            return appointment_id
        except pyodbc.IntegrityError as error:
            conn.rollback()
            if "one_scheduled_per_slot" in str(error):
                raise SlotUnavailableError("Slot is no longer available")
            raise
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()