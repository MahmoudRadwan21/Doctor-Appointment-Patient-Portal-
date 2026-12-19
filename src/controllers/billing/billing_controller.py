"""Routes for FR-23 Billing & Invoice Management."""
from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from models.errors import AppointmentAccessError
from models.invoice import Invoice, InvoiceError
from repositories.invoice_repository import InvoiceRepository
from utils.decorators import role_required

bp = Blueprint('billing', __name__, url_prefix='/billing')

_ERROR_MESSAGES = {
    'billing_invalid_items': 'Please enter between 1 and 30 valid invoice items (description required, quantity >= 1, price >= 0).',
    'billing_invalid_appointment': 'Invalid appointment or user reference.',
    'billing_cancelled_appointment': 'Cannot create an invoice for a cancelled appointment.',
    'billing_invoice_exists': 'An invoice already exists for this appointment.',
    'billing_invalid_status': 'Payment status must be Paid or Unpaid.',
}


def _items(form):
    descriptions, quantities, prices = form.getlist('description'), form.getlist('quantity'), form.getlist('unit_price')
    if not (len(descriptions) == len(quantities) == len(prices)):
        return []
    return [{'description': d, 'quantity': q, 'unit_price': p} for d, q, p in zip(descriptions, quantities, prices) if d.strip() or q.strip() or p.strip()]


@bp.get('/invoices')
@role_required('patient')
def patient_list():
    return render_template('patient/invoices.html', invoices=Invoice.list_for_patient(session['user_id']))


@bp.get('/invoices/<int:invoice_id>')
@role_required('patient', 'doctor', 'receptionist')
def view(invoice_id):
    try:
        invoice = Invoice.find_for_user(invoice_id, session['user_id'], session['role'])
    except AppointmentAccessError:
        abort(403)
    if invoice is None:
        abort(404)
    return render_template('patient/invoice.html', invoice=invoice)


@bp.get('/appointments/<int:appointment_id>/new')
@role_required('receptionist')
def create_form(appointment_id):
    appointment = InvoiceRepository.appointment_summary(appointment_id)
    if appointment is None:
        abort(404)
    return render_template('receptionist/invoice_create.html', appointment=appointment)


@bp.post('/appointments/<int:appointment_id>')
@role_required('receptionist')
def create(appointment_id):
    try:
        invoice_id = Invoice.create(appointment_id, session['user_id'], _items(request.form))
    except LookupError:
        abort(404)
    except InvoiceError as error:
        flash(_ERROR_MESSAGES.get(str(error), str(error)), 'error')
        return redirect(url_for('billing.create_form', appointment_id=appointment_id))
    flash('Invoice created successfully.', 'success')
    return redirect(url_for('billing.view', invoice_id=invoice_id))


@bp.post('/invoices/<int:invoice_id>/status')
@role_required('receptionist')
def change_status(invoice_id):
    try:
        Invoice.update_status(invoice_id, request.form.get('status', ''))
    except LookupError:
        abort(404)
    except InvoiceError as error:
        flash(_ERROR_MESSAGES.get(str(error), str(error)), 'error')
    else:
        flash('Invoice status updated.', 'success')
    return redirect(url_for('billing.view', invoice_id=invoice_id))
