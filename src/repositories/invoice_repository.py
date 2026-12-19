"""SQL persistence for FR-23 invoices."""
from models import db


class InvoiceRepository:
    @staticmethod
    def appointment_summary(appointment_id):
        rows = db.query(
            "SELECT a.appointment_id, a.patient_id, a.status, pu.full_name AS patient_name, "
            "s.doctor_id, du.full_name AS doctor_name, s.start_time "
            "FROM appointments a JOIN users pu ON pu.user_id=a.patient_id "
            "JOIN slots s ON s.slot_id=a.slot_id JOIN users du ON du.user_id=s.doctor_id "
            "WHERE a.appointment_id=?", (appointment_id,))
        return rows[0] if rows else None

    @staticmethod
    def invoice_exists_for_appointment(appointment_id):
        return bool(db.query("SELECT invoice_id FROM invoices WHERE appointment_id=?", (appointment_id,)))

    @staticmethod
    def create(appointment_id, patient_id, created_by, items):
        conn = db.get_connection()
        try:
            cur = conn.cursor()
            cur.execute("INSERT INTO invoices (appointment_id,patient_id,created_by,status,total_amount) OUTPUT INSERTED.invoice_id VALUES (?,?,?,'Unpaid',0)", (appointment_id, patient_id, created_by))
            invoice_id = cur.fetchone()[0]
            total = 0
            for item in items:
                line_total = item['quantity'] * item['unit_price']
                total += line_total
                cur.execute("INSERT INTO invoice_items (invoice_id,description,quantity,unit_price,line_total) VALUES (?,?,?,?,?)", (invoice_id, item['description'], item['quantity'], item['unit_price'], line_total))
            cur.execute("UPDATE invoices SET total_amount=? WHERE invoice_id=?", (total, invoice_id))
            conn.commit()
            return invoice_id
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def find_by_id(invoice_id):
        rows = db.query(
            "SELECT i.invoice_id,i.appointment_id,i.patient_id,i.created_by,i.issued_at,i.status,i.total_amount, "
            "pu.full_name AS patient_name,du.full_name AS doctor_name,s.start_time,s.doctor_id "
            "FROM invoices i JOIN appointments a ON a.appointment_id=i.appointment_id "
            "JOIN users pu ON pu.user_id=i.patient_id JOIN slots s ON s.slot_id=a.slot_id "
            "JOIN users du ON du.user_id=s.doctor_id WHERE i.invoice_id=?", (invoice_id,))
        if not rows:
            return None
        items = db.query("SELECT item_id,description,quantity,unit_price,line_total FROM invoice_items WHERE invoice_id=? ORDER BY item_id", (invoice_id,))
        return {'header': rows[0], 'items': items}

    @staticmethod
    def list_for_patient(patient_id):
        return db.query(
            "SELECT i.invoice_id,i.appointment_id,i.issued_at,i.status,i.total_amount,du.full_name AS doctor_name,s.start_time "
            "FROM invoices i JOIN appointments a ON a.appointment_id=i.appointment_id "
            "JOIN slots s ON s.slot_id=a.slot_id JOIN users du ON du.user_id=s.doctor_id "
            "WHERE i.patient_id=? ORDER BY i.issued_at DESC", (patient_id,))

    @staticmethod
    def update_status(invoice_id, status):
        return db.execute("UPDATE invoices SET status=? WHERE invoice_id=?", (status, invoice_id))
