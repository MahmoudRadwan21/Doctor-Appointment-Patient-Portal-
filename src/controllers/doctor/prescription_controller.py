from flask import Blueprint, Response, abort, flash, redirect, render_template, request, session, url_for

from models.activity_logger import ActivityLogger
from models.errors import AppointmentAccessError
from models.prescription import AllergyWarning, Prescription, PrescriptionError
from utils.decorators import role_required
from utils.translation import t

bp = Blueprint("prescription", __name__)

FIELDS = ("drug_name", "dosage", "frequency", "duration")


def read_items(form):
    columns = [form.getlist(name) for name in FIELDS]
    items = []
    for row in zip(*columns):
        cleaned = [value.strip() for value in row]
        if any(cleaned):
            items.append(dict(zip(FIELDS, cleaned)))
    return items


@bp.route("/doctor/appointments/<int:appointment_id>/prescription", methods=["GET", "POST"])
@role_required("doctor")
def issue(appointment_id):
    doctor_id = session["user_id"]
    try:
        appointment = Prescription.appointment_for_doctor(appointment_id, doctor_id)
    except LookupError:
        abort(404)
    except AppointmentAccessError:
        abort(403)

    context = {
        "appointment": appointment,
        "summary": Prescription.patient_summary(appointment.patient_id),
        "previous": Prescription.list_for_patient(appointment.patient_id)[:5],
        "items": [],
        "notes": "",
        "allergy_drugs": [],
    }

    if request.method == "POST":
        items = read_items(request.form)
        notes = request.form.get("notes", "")
        confirmed = request.form.get("confirm_allergy") == "true"
        context["items"] = items
        context["notes"] = notes
        try:
            prescription_id = Prescription.issue(appointment_id, doctor_id, items, notes, confirmed)
        except AllergyWarning as warning:
            context["allergy_drugs"] = warning.drugs
            return render_template("doctor/prescription_form.html", **context)
        except PrescriptionError as error:
            flash(t(str(error)), "error")
            return render_template("doctor/prescription_form.html", **context), 400
        flash(t("rx_issued", id=prescription_id), "success")
        return redirect(url_for("prescription.view", prescription_id=prescription_id))

    return render_template("doctor/prescription_form.html", **context)


@bp.route("/prescriptions")
@role_required("patient")
def my_prescriptions():
    return render_template(
        "patient/prescriptions.html",
        prescriptions=Prescription.list_for_patient(session["user_id"]),
    )


@bp.route("/prescriptions/<int:prescription_id>")
@role_required("patient", "doctor")
def view(prescription_id):
    rx = Prescription.find_by_id(prescription_id)
    if rx is None:
        abort(404)
    if not Prescription.can_view(rx["header"], session["user_id"], session["role"]):
        abort(403)
    return render_template("patient/prescription.html", rx=rx)


@bp.route("/prescriptions/<int:prescription_id>/download")
@role_required("patient", "doctor")
def download(prescription_id):
    """FR-25: download a plain-text summary of an authorized prescription."""
    rx = Prescription.find_by_id(prescription_id)
    if rx is None:
        abort(404)
    if not Prescription.can_view(rx["header"], session["user_id"], session["role"]):
        abort(403)
    summary_text = Prescription.format_text_summary(rx)
    ActivityLogger.log(session["user_id"], "prescription_downloaded", f"prescription_id={prescription_id}")
    return Response(
        summary_text,
        content_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename=prescription_{prescription_id}.txt"},
    )
