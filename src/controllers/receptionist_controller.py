from datetime import date, datetime

from flask import Blueprint, abort, flash, render_template, request

from models.appointment import Appointment
from models.doctor import Doctor
from utils.decorators import role_required
from utils.translation import t

bp = Blueprint("receptionist", __name__, url_prefix="/reception")

STATUSES = ("Scheduled", "Completed", "Cancelled", "No-Show")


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