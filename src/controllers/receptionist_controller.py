from datetime import date, datetime

from flask import (
    Blueprint, abort, flash, redirect, render_template, request, session, url_for,
)

from models.appointment import Appointment
from models.doctor import Doctor
from models.errors import InvalidStateError, SlotUnavailableError
from models.patient import Patient
from models.slot import Slot
from utils.decorators import role_required
from utils.translation import t

bp = Blueprint("receptionist", __name__, url_prefix="/reception")

STATUSES = ("Scheduled", "Completed", "Cancelled", "No-Show")


def parse_day(text):
    try:
        return date.fromisoformat(text)
    except ValueError:
        return date.today()


@bp.get("/appointments")
@role_required("receptionist")
def appointment_list():
    """FR-12: all appointments across doctors."""
    status = request.args.get("status") or None
    if status is not None and status not in STATUSES:
        abort(400)
    doctor_id = request.args.get("doctor_id", type=int)

    day = None
    day_text = request.args.get("day", "").strip()
    if day_text:
        try:
            day = date.fromisoformat(day_text)
        except ValueError:
            flash(t("rec_invalid_date"), "error")

    return render_template(
        "receptionist/appointments.html",
        appointments=Appointment.list_all(status, doctor_id, day),
        doctors=Doctor.list_all(),
        statuses=STATUSES,
        filters={"status": status, "doctor_id": doctor_id, "day": day_text},
        now=datetime.now(),
    )


@bp.get("/book")
@role_required("receptionist")
def book_form():
    """FR-12: book on behalf of a patient (search, pick doctor/day, pick slot)."""
    q = request.args.get("q", "").strip()
    patient_id = request.args.get("patient_id", type=int)
    doctor_id = request.args.get("doctor_id", type=int)
    day = parse_day(request.args.get("day", ""))

    patients = Patient.search(q) if q else []
    patient = Patient.find_by_id(patient_id) if patient_id else None
    if patient_id and patient is None:
        flash(t("rec_patient_not_found"), "error")

    slots = []
    if patient and doctor_id:
        slots = Slot.find_available(doctor_id, day)

    return render_template(
        "receptionist/book.html",
        q=q,
        patients=patients,
        patient=patient,
        doctors=Doctor.list_all(),
        doctor_id=doctor_id,
        day=day,
        slots=slots,
        now=datetime.now(),
    )


@bp.post("/book")
@role_required("receptionist")
def book():
    patient_id = request.form.get("patient_id", type=int)
    doctor_id = request.form.get("doctor_id", type=int)
    slot_id = request.form.get("slot_id", type=int)
    kind = request.form.get("type")
    reason = request.form.get("reason", "").strip()
    day = request.form.get("day", "")
    if (
        None in (patient_id, doctor_id, slot_id)
        or kind not in ("In-person", "Online")
        or len(reason) > 500
    ):
        abort(400)
    if Patient.find_by_id(patient_id) is None:
        abort(404)

    try:
        Appointment.book(
            patient_id, slot_id, kind, reason or None, doctor_id=doctor_id
        )
    except SlotUnavailableError:
        flash(t("rec_slot_taken"), "error")
        return redirect(
            url_for(
                "receptionist.book_form",
                patient_id=patient_id, doctor_id=doctor_id, day=day,
            )
        )
    flash(t("rec_booked"), "success")
    return redirect(url_for("receptionist.appointment_list"))



@bp.get("/appointments/<int:appointment_id>/reschedule")
@role_required("receptionist")
def reschedule_form(appointment_id):
    details = Appointment.cancellation_details(appointment_id)
    if details is None:
        abort(404)
    now = datetime.now()
    if details.status != "Scheduled" or details.start_time <= now:
        flash(t("rec_cannot_reschedule"), "error")
        return redirect(url_for("receptionist.appointment_list"))

    day = parse_day(request.args.get("day", ""))
    if request.args.get("day") is None:
        day = max(details.start_time.date(), date.today())

    return render_template(
        "receptionist/reschedule.html",
        appointment=details,
        doctor=Doctor.find_by_id(details.doctor_id),
        patient=Patient.find_by_id(details.patient_id),
        day=day,
        slots=Slot.find_available(details.doctor_id, day),
        now=now,
    )


@bp.post("/appointments/<int:appointment_id>/reschedule")
@role_required("receptionist")
def reschedule(appointment_id):
    slot_id = request.form.get("slot_id", type=int)
    day = request.form.get("day", "")
    if slot_id is None:
        abort(400)
    try:
        Appointment.reschedule(appointment_id, slot_id, session["user_id"])
    except LookupError:
        abort(404)
    except SlotUnavailableError:
        flash(t("rec_slot_taken"), "error")
        return redirect(
            url_for(
                "receptionist.reschedule_form",
                appointment_id=appointment_id, day=day,
            )
        )
    except InvalidStateError:
        flash(t("rec_cannot_reschedule"), "error")
        return redirect(url_for("receptionist.appointment_list"))
    flash(t("rec_rescheduled"), "success")
    return redirect(url_for("receptionist.appointment_list"))