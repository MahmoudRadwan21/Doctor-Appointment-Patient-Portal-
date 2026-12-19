"""Business rules for FR-23 Billing & Invoice Management."""
from decimal import Decimal, InvalidOperation
from models.errors import AppointmentAccessError
from repositories.invoice_repository import InvoiceRepository


class InvoiceError(ValueError):
    pass


class Invoice:
    ALLOWED_STATUSES = ('Paid', 'Unpaid')

    @staticmethod
    def validate_items(items):
        if not isinstance(items, list) or not items or len(items) > 30:
            raise InvoiceError('billing_invalid_items')
        cleaned = []
        for item in items:
            description = str(item.get('description', '')).strip()
            try:
                quantity = int(item.get('quantity'))
                price = Decimal(str(item.get('unit_price'))).quantize(Decimal('0.01'))
            except (TypeError, ValueError, InvalidOperation):
                raise InvoiceError('billing_invalid_items')
            if not description or len(description) > 255 or quantity < 1 or quantity > 10000 or not price.is_finite() or price < 0:
                raise InvoiceError('billing_invalid_items')
            cleaned.append({'description': description, 'quantity': quantity, 'unit_price': price})
        return cleaned

    @staticmethod
    def create(appointment_id, created_by, items):
        if not appointment_id or not created_by:
            raise InvoiceError('billing_invalid_appointment')
        appointment = InvoiceRepository.appointment_summary(appointment_id)
        if appointment is None:
            raise LookupError('Appointment not found')
        if appointment.status == 'Cancelled':
            raise InvoiceError('billing_cancelled_appointment')
        cleaned = Invoice.validate_items(items)
        if InvoiceRepository.invoice_exists_for_appointment(appointment_id):
            raise InvoiceError('billing_invoice_exists')
        return InvoiceRepository.create(appointment_id, appointment.patient_id, created_by, cleaned)

    @staticmethod
    def list_for_patient(patient_id):
        return InvoiceRepository.list_for_patient(patient_id)

    @staticmethod
    def find_for_user(invoice_id, user_id, role):
        invoice = InvoiceRepository.find_by_id(invoice_id)
        if invoice is None:
            return None
        header = invoice['header']
        if role == 'patient' and int(header.patient_id) != int(user_id):
            raise AppointmentAccessError()
        if role == 'doctor' and int(header.doctor_id) != int(user_id):
            raise AppointmentAccessError()
        if role not in ('patient', 'doctor', 'receptionist'):
            raise AppointmentAccessError()
        return invoice

    @staticmethod
    def update_status(invoice_id, status):
        if status not in Invoice.ALLOWED_STATUSES:
            raise InvoiceError('billing_invalid_status')
        if InvoiceRepository.find_by_id(invoice_id) is None:
            raise LookupError('Invoice not found')
        InvoiceRepository.update_status(invoice_id, status)
        return True
