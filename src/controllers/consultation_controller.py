import secrets

from flask import (
    Blueprint, abort, flash, redirect, render_template, request, session, url_for,
)

from models.consultation_request import ConsultationRequest
from models.errors import AppointmentAccessError, ConsultationError
from utils.decorators import role_required
from utils.translation import t

bp = Blueprint("consultation", __name__, url_prefix="/consultations")


@bp.post("/request")
@role_required("patient")
def request_consultation():
    """FR-15 (Part 1): patient requests an online consultation for a scheduled Online appointment."""
    appointment_id = request.form.get("appointment_id", type=int)
    if appointment_id is None:
        abort(400)
    try:
        ConsultationRequest.create(appointment_id, session["user_id"])
    except LookupError:
        abort(404)
    except AppointmentAccessError:
        abort(403)
    except ConsultationError:
        flash(t("cons_request_error"), "error")
    else:
        flash(t("cons_request_sent"), "success")
    return redirect(url_for("appointment.my_appointments"))


@bp.get("/pending")
@role_required("receptionist")
def pending_requests():
    """FR-15 (Part 2): receptionist views pending and sent online consultation requests."""
    return render_template(
        "receptionist/consultations.html",
        pending=ConsultationRequest.find_pending(),
        sent=ConsultationRequest.find_sent(),
    )


@bp.post("/<int:request_id>/set-link")
@role_required("receptionist")
def set_meeting_link(request_id):
    """FR-15 (Part 2): receptionist generates a Jitsi meeting link for a pending request."""
    link = f"https://meet.jit.si/clinic-{secrets.token_urlsafe(12)}"
    try:
        ConsultationRequest.set_link(request_id, link, session["user_id"])
    except ConsultationError:
        flash(t("cons_link_error"), "error")
    else:
        flash(t("cons_link_sent", link=link), "success")
    return redirect(url_for("consultation.pending_requests"))