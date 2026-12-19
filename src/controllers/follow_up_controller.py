
from datetime import date

from flask import (
    Blueprint, abort, flash, redirect, render_template,
    request, session, url_for,
)

from models.follow_up import FollowUp
from models.errors import AppointmentAccessError
from utils.decorators import role_required

bp = Blueprint("follow_up", __name__, url_prefix="/follow-ups")


@bp.get("/mine")
@role_required("patient")
def mine():
    return render_template(
        "patient/follow_ups.html",
        follow_ups=FollowUp.list_for_patient(session["user_id"]),
        today=date.today(),
    )


@bp.get("/doctor")
@role_required("doctor")
def doctor_list():
    return render_template(
        "doctor/follow_ups.html",
        follow_ups=FollowUp.list_for_doctor(session["user_id"]),
        today=date.today(),
    )


@bp.post("/<int:appointment_id>/schedule")
@role_required("doctor")
def schedule(appointment_id):
    due_date = request.form.get("due_date", "")
    instructions = request.form.get("instructions", "")

    try:
        FollowUp.schedule(
            appointment_id,
            session["user_id"],
            due_date,
            instructions,
        )
        flash("Follow-up scheduled successfully.", "success")
    except PermissionError:
        abort(403)
    except LookupError:
        abort(404)
    except ValueError as error:
        flash(str(error), "error")

    return redirect(url_for("follow_up.doctor_list"))


@bp.post("/<int:follow_up_id>/report")
@role_required("patient")
def submit_report(follow_up_id):
    symptoms = request.form.get("symptoms", "")

    try:
        FollowUp.submit_report(
            follow_up_id,
            session["user_id"],
            symptoms,
        )
        flash("Your follow-up report was submitted.", "success")
    except PermissionError:
        abort(403)
    except LookupError:
        abort(404)
    except ValueError as error:
        flash(str(error), "error")

    return redirect(url_for("follow_up.mine"))


@bp.post("/<int:follow_up_id>/review")
@role_required("doctor")
def review(follow_up_id):
    response = request.form.get("response", "")

    try:
        FollowUp.respond(
            follow_up_id,
            session["user_id"],
            response,
        )
        flash("Follow-up report reviewed successfully.", "success")
    except PermissionError:
        abort(403)
    except LookupError:
        abort(404)
    except ValueError as error:
        flash(str(error), "error")

    return redirect(url_for("follow_up.doctor_list"))
