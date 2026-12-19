import re
import secrets
from datetime import date, datetime

from flask import (
    Blueprint, abort, flash, redirect, render_template, request, session, url_for,
)

from models.activity_logger import ActivityLogger
from models.appointment import Appointment
from models.doctor import Doctor
from models.errors import InvalidStateError, SlotUnavailableError
from models.patient import Patient
from models.slot import Slot
from models.user import EmailAlreadyUsedError, User
from utils.decorators import role_required
from utils.translation import t

bp = Blueprint("receptionist", __name__, url_prefix="/reception")

STATUSES = ("Scheduled", "Completed", "Cancelled", "No-Show")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^[0-9+\-\s]{6,20}$")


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


@bp.post("/register-patient")
@role_required("receptionist")
def register_patient():
    """FR-12 (UC-12 alt flow): register a walk-in patient with a temporary password."""
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip()
    phone = request.form.get("phone", "").strip()
    dob_text = request.form.get("date_of_birth", "").strip()
    gender = request.form.get("gender", "")
    consent = request.form.get("consent") == "on"

    try:
        dob = date.fromisoformat(dob_text)
    except ValueError:
        dob = None

    valid = (
        bool(full_name) and len(full_name) <= 100
        and bool(email) and len(email) <= 255 and bool(EMAIL_RE.match(email))
        and (not phone or bool(PHONE_RE.match(phone)))
        and dob is not None and 1900 <= dob.year and dob <= date.today()
        and gender in ("Male", "Female")
        and consent
    )
    if not valid:
        flash(t("rec_reg_invalid"), "error")
        return redirect(url_for("receptionist.book_form"))

    temp_password = secrets.token_urlsafe(9)
    try:
        patient_id = User.register_patient(
            full_name,
            email,
            temp_password,
            phone or None,
            dob,
            gender,
            must_change_password=True,
        )
    except EmailAlreadyUsedError:
        flash(t("rec_email_used"), "error")
        return redirect(url_for("receptionist.book_form"))

    ActivityLogger.log(
        session["user_id"],
        "receptionist_registered_patient",
        f"Registered patient #{patient_id}",
    )
    flash(t("rec_patient_registered", email=email, password=temp_password), "success")
    return redirect(url_for("receptionist.book_form", patient_id=patient_id))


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