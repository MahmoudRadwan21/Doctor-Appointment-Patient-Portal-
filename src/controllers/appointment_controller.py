from datetime import datetime
from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from models.appointment import Appointment
from models.errors import (
    AppointmentAccessError,
    InvalidStateError,
    SlotUnavailableError,
)
from utils.decorators import role_required

bp = Blueprint("appointment", __name__, url_prefix="/appointments")


@bp.post("/book")
@role_required("patient")
def book():
    slot_id = request.form.get("slot_id", type=int)
    doctor_id = request.form.get("doctor_id", type=int)
    kind = request.form.get("type")
    reason = request.form.get("reason", "").strip()
    if (
        slot_id is None
        or doctor_id is None
        or kind not in ("In-person", "Online")
        or len(reason) > 500
    ):
        abort(400)
    try:
        Appointment.book(session["user_id"], slot_id, kind, reason or None, doctor_id=doctor_id)
    except SlotUnavailableError:
        flash("This slot is no longer free, please choose another one", "error")
        return redirect(
            url_for(
                "doctor_search.view_profile",
                doctor_id=doctor_id,
                date=request.form.get("date"),
            )
        )
    flash("Your appointment is booked", "success")
    return redirect(url_for("appointment.my_appointments"))


@bp.get("/my")
@role_required("patient")
def my_appointments():
    return render_template(
        "patient/my_appointments.html",
        appointments=Appointment.list_for_patient(session["user_id"]),
        now=datetime.now(),
    )


def back_after_cancel():
    if session["role"] == "patient":
        return redirect(url_for("appointment.my_appointments"))
    return redirect(url_for("auth.home"))


@bp.post("/<int:appointment_id>/cancel")
@role_required("patient", "receptionist")
def cancel(appointment_id):
    d = Appointment.cancellation_details(appointment_id)
    if d is None:
        abort(404)
    if session["role"] == "patient" and int(d.patient_id) != int(session["user_id"]):
        abort(403)
    if d.status != "Scheduled":
        flash("Only scheduled appointments can be cancelled.", "error")
        return back_after_cancel()
    if d.start_time <= datetime.now():
        flash("Past appointments cannot be cancelled.", "error")
        return back_after_cancel()
    confirmed = request.form.get("confirmed") == "true"
    if Appointment.is_late_cancellation(appointment_id) and not confirmed:
        return render_template("patient/cancel_warning.html", appointment=d)
    try:
        Appointment.cancel(
            appointment_id, session["user_id"], session["role"], confirmed
        )
    except AppointmentAccessError:
        abort(403)
    except (InvalidStateError, ValueError) as e:
        flash(str(e), "error")
    except LookupError:
        abort(404)
    else:
        flash("Appointment cancelled successfully.", "success")
    return back_after_cancel()
@bp.get("/doctor")
@role_required("doctor")
def doctor_appointments():
    return render_template(
        "doctor/appointments.html",
        appointments=Appointment.list_for_doctor(session["user_id"]),
        now=datetime.now(),
    )


@bp.post("/<int:appointment_id>/status")
@role_required("doctor")
def update_appointment_status(appointment_id):
    new_status = request.form.get("status", "")

    if new_status not in ("Completed", "No-Show"):
        abort(400)

    try:
        Appointment.update_status(
            appointment_id,
            session["user_id"],
            new_status,
        )
    except AppointmentAccessError:
        abort(403)
    except LookupError:
        abort(404)
    except InvalidStateError as error:
        flash(str(error), "error")
    else:
        flash("Appointment status updated successfully.", "success")

    return redirect(url_for("appointment.doctor_appointments"))
