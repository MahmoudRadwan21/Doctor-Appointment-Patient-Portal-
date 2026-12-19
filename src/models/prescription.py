import re

from models import db
from models.errors import AppointmentAccessError
from models.events import EventPublisher
from models.medical_history import MedicalHistory

FIELD_LIMITS = {"drug_name": 100, "dosage": 50, "frequency": 50, "duration": 50}
SPLIT = r"[,;\n،]+"


class PrescriptionError(Exception):
    pass


class AllergyWarning(Exception):
    def __init__(self, drugs):
        super().__init__("Allergy warning")
        self.drugs = drugs


class Prescription:
    @staticmethod
    def appointment_for_doctor(appointment_id, doctor_id):
        rows = db.query(
            "SELECT a.appointment_id, a.patient_id, a.status, a.type, a.reason, "
            "s.start_time, s.doctor_id, u.full_name AS patient_name "
            "FROM appointments a "
            "JOIN slots s ON s.slot_id = a.slot_id "
            "JOIN users u ON u.user_id = a.patient_id "
            "WHERE a.appointment_id = ?",
            (appointment_id,),
        )
        if not rows:
            raise LookupError("Appointment not found")
        if int(rows[0].doctor_id) != int(doctor_id):
            raise AppointmentAccessError()
        return rows[0]

    @staticmethod
    def patient_summary(patient_id):
        history = MedicalHistory.latest(patient_id)
        allergies = []
        if history is not None and history.allergies:
            allergies = [a.strip() for a in re.split(SPLIT, history.allergies) if a.strip()]
        counts = db.query(
            "SELECT COUNT(*) AS total FROM appointments WHERE patient_id = ? AND status = 'No-Show'",
            (patient_id,),
        )
        return {"allergies": allergies, "no_shows": counts[0].total if counts else 0}

    @staticmethod
    def has_allergy(patient_id, drug_name):
        drug = (drug_name or "").strip().lower()
        if not drug:
            return False
        history = MedicalHistory.latest(patient_id)
        if history is None or not history.allergies:
            return False
        for entry in re.split(SPLIT, history.allergies.lower()):
            entry = entry.strip()
            if not entry:
                continue
            if entry == drug or entry in drug or (len(drug) >= 4 and drug in entry):
                return True
        return False

    @staticmethod
    def validate_items(items):
        if not items:
            raise PrescriptionError("rx_invalid_items")
        for item in items:
            for field, limit in FIELD_LIMITS.items():
                value = (item.get(field) or "").strip()
                if not value or len(value) > limit:
                    raise PrescriptionError("rx_invalid_items")
                item[field] = value

    @staticmethod
    def issue(appointment_id, doctor_id, items, notes, confirm_allergy=False):
        appointment = Prescription.appointment_for_doctor(appointment_id, doctor_id)
        if appointment.status == "Cancelled":
            raise PrescriptionError("rx_cancelled")
        Prescription.validate_items(items)
        notes = (notes or "").strip()
        if len(notes) > 1000:
            raise PrescriptionError("rx_notes_long")
        flagged = [
            item["drug_name"]
            for item in items
            if Prescription.has_allergy(appointment.patient_id, item["drug_name"])
        ]
        if flagged:
            if not confirm_allergy:
                raise AllergyWarning(flagged)
            notes = (notes + " | Allergy warning confirmed for: " + ", ".join(flagged)).strip(" |")[:1000]

        conn = db.get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO prescriptions (appointment_id, doctor_id, notes) "
                "OUTPUT INSERTED.prescription_id VALUES (?, ?, ?)",
                (appointment_id, doctor_id, notes or None),
            )
            prescription_id = cur.fetchone()[0]
            for item in items:
                cur.execute(
                    "INSERT INTO prescription_items (prescription_id, drug_name, dosage, frequency, duration) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (prescription_id, item["drug_name"], item["dosage"], item["frequency"], item["duration"]),
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

        EventPublisher.publish(
            "prescription_issued",
            {
                "prescription_id": prescription_id,
                "appointment_id": appointment_id,
                "patient_id": appointment.patient_id,
                "doctor_id": doctor_id,
            },
        )
        return prescription_id

    @staticmethod
    def items_for(prescription_id):
        return db.query(
            "SELECT item_id, drug_name, dosage, frequency, duration "
            "FROM prescription_items WHERE prescription_id = ? ORDER BY item_id",
            (prescription_id,),
        )

    @staticmethod
    def find_by_id(prescription_id):
        rows = db.query(
            "SELECT p.prescription_id, p.appointment_id, p.doctor_id, p.issued_at, p.notes, "
            "a.patient_id, du.full_name AS doctor_name, pu.full_name AS patient_name "
            "FROM prescriptions p "
            "JOIN appointments a ON a.appointment_id = p.appointment_id "
            "JOIN users du ON du.user_id = p.doctor_id "
            "JOIN users pu ON pu.user_id = a.patient_id "
            "WHERE p.prescription_id = ?",
            (prescription_id,),
        )
        if not rows:
            return None
        return {"header": rows[0], "items": Prescription.items_for(prescription_id)}

    @staticmethod
    def list_for_patient(patient_id):
        headers = db.query(
            "SELECT p.prescription_id, p.issued_at, p.notes, u.full_name AS doctor_name "
            "FROM prescriptions p "
            "JOIN appointments a ON a.appointment_id = p.appointment_id "
            "JOIN users u ON u.user_id = p.doctor_id "
            "WHERE a.patient_id = ? ORDER BY p.issued_at DESC",
            (patient_id,),
        )
        return [
            {"header": h, "items": Prescription.items_for(h.prescription_id)}
            for h in headers
        ]

    @staticmethod
    def can_view(header, user_id, role):
        if role == "patient":
            return int(header.patient_id) == int(user_id)
        if role == "doctor":
            return int(header.doctor_id) == int(user_id)
        return False


    @staticmethod
    def format_text_summary(rx):
        """FR-25: render a prescription dict into a downloadable UTF-8 plain-text summary."""
        header = rx["header"]
        issued = (
            header.issued_at.strftime("%Y-%m-%d %H:%M")
            if hasattr(header.issued_at, "strftime")
            else str(header.issued_at)
        )
        lines = [
            f"Prescription #{header.prescription_id}",
            f"Issued: {issued}",
            f"Doctor: {header.doctor_name}",
            f"Patient: {header.patient_name}",
            "",
            "Medications:",
        ]
        for idx, item in enumerate(rx["items"], start=1):
            lines.append(
                f"{idx}. {item.drug_name} - {item.dosage} | {item.frequency} | {item.duration}"
            )
        if header.notes:
            lines.extend(["", f"Notes: {header.notes}"])
        return "\n".join(lines) + "\n"
