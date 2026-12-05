from models import db
from models.errors import MedicalHistoryAccessError


class MedicalHistory:
    FIELDS = ("diagnoses", "allergies", "chronic_conditions", "notes")

    @staticmethod
    def latest(pid):
        rows = db.query(
            "SELECT TOP 1 version_id,patient_id,version_no,diagnoses,allergies,chronic_conditions,notes,updated_by,updated_at FROM medical_history_versions WHERE patient_id=? ORDER BY version_no DESC",
            (pid,),
        )
        return rows[0] if rows else None

    @staticmethod
    def list_versions(pid):
        return db.query(
            "SELECT h.version_id,h.patient_id,h.version_no,h.diagnoses,h.allergies,h.chronic_conditions,h.notes,h.updated_by,h.updated_at,u.full_name AS updated_by_name FROM medical_history_versions h JOIN users u ON u.user_id=h.updated_by WHERE h.patient_id=? ORDER BY h.version_no DESC",
            (pid,),
        )

    @staticmethod
    def get_version(pid, vid):
        rows = db.query(
            "SELECT version_id,patient_id,version_no,diagnoses,allergies,chronic_conditions,notes,updated_by,updated_at FROM medical_history_versions WHERE patient_id=? AND version_id=?",
            (pid, vid),
        )
        return rows[0] if rows else None

    @staticmethod
    def add_version(
        patient_id, updated_by, diagnoses, allergies, chronic_conditions, notes
    ):
        vals = tuple(
            (v or "").strip() for v in (diagnoses, allergies, chronic_conditions, notes)
        )
        conn = db.get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT TOP 1 version_no,diagnoses,allergies,chronic_conditions,notes FROM medical_history_versions WITH (UPDLOCK,HOLDLOCK) WHERE patient_id=? ORDER BY version_no DESC",
                (patient_id,),
            )
            last = cur.fetchone()
            if last:
                if tuple((v or "").strip() for v in last[1:5]) == vals:
                    conn.commit()
                    return None
                number = int(last[0]) + 1
            else:
                number = 1
            cur.execute(
                "INSERT INTO medical_history_versions(patient_id,version_no,diagnoses,allergies,chronic_conditions,notes,updated_by) OUTPUT INSERTED.version_id VALUES(?,?,?,?,?,?,?)",
                (patient_id, number, *vals, updated_by),
            )
            vid = cur.fetchone()[0]
            conn.commit()
            return vid
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def doctor_can_view(doctor_id, patient_id):
        rows = db.query(
            "SELECT TOP 1 1 FROM appointments a JOIN slots s ON s.slot_id=a.slot_id WHERE s.doctor_id=? AND a.patient_id=? AND a.status IN ('Scheduled','Completed')",
            (doctor_id, patient_id),
        )
        return bool(rows)

    @staticmethod
    def list_patients(doctor_id):
        return db.query(
            "SELECT DISTINCT u.user_id,u.full_name FROM appointments a JOIN slots s ON s.slot_id=a.slot_id JOIN users u ON u.user_id=a.patient_id WHERE s.doctor_id=? AND a.status IN ('Scheduled','Completed') ORDER BY u.full_name",
            (doctor_id,),
        )

    @staticmethod
    def require_doctor_access(doctor_id, patient_id):
        if not MedicalHistory.doctor_can_view(doctor_id, patient_id):
            raise MedicalHistoryAccessError()
