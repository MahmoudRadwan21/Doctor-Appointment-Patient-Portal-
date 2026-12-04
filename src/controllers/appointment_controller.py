from flask import (Blueprint, abort, flash, redirect, request, session,
                   url_for)

from models.appointment import Appointment
from models.errors import SlotUnavailableError
from utils.decorators import role_required

appointment_bp = Blueprint("appointment", __name__, url_prefix="/appointments")


@appointment_bp.post("/book")
@role_required("patient")
def book():
    slot_id = request.form.get("slot_id", type=int)
    doctor_id = request.form.get("doctor_id", type=int)
    appointment_type = request.form.get("type")
    reason = request.form.get("reason", "").strip()

    if (slot_id is None or doctor_id is None
            or appointment_type not in ("In-person", "Online")
            or len(reason) > 500):
        abort(400)

    try:
        Appointment.book(session["user_id"], slot_id,
                         appointment_type, reason or None)
    except SlotUnavailableError:
        flash("This slot is no longer free, please choose another one", "error")
        return redirect(url_for("doctor_search.view_profile",
                                doctor_id=doctor_id,
                                date=request.form.get("date")))

    flash("Your appointment is booked", "success")
    return redirect(url_for("appointment.my_appointments"))