from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from models.activity_logger import ActivityLogger
from models.patient import Patient, PatientProfileError
from utils.decorators import role_required
from utils.translation import t

bp = Blueprint("patient", __name__, url_prefix="/patient")


@bp.route("/dashboard")
@role_required("patient")
def dashboard():
    return render_template("patient/dashboard.html")


@bp.route("/profile", methods=["GET", "POST"])
@role_required("patient")
def profile():
    """FR-23: allow signed-in patients to view and update their profile."""
    user_id = session["user_id"]
    patient = Patient.find_by_id(user_id)
    if patient is None:
        abort(404)

    if request.method == "POST":
        submitted_name = request.form.get("full_name", "")
        submitted_phone = request.form.get("phone", "")
        try:
            updated = Patient.update_profile(user_id, submitted_name, submitted_phone)
        except LookupError:
            abort(404)
        except PatientProfileError as error:
            flash(t(str(error)), "error")
            return render_template(
                "patient/profile.html",
                patient=patient,
                full_name=submitted_name,
                phone=submitted_phone,
            ), 400

        session["full_name"] = updated.full_name
        ActivityLogger.log(user_id, "profile_updated")
        flash(t("msg_profile_updated"), "success")
        return redirect(url_for("patient.profile"))

    return render_template(
        "patient/profile.html",
        patient=patient,
        full_name=patient.full_name,
        phone=patient.phone or "",
    )
