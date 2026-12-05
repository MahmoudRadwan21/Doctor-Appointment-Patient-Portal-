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
from models.errors import MedicalHistoryAccessError
from models.medical_history import MedicalHistory
from utils.decorators import role_required

bp = Blueprint("medical_history", __name__, url_prefix="/medical-history")


@bp.get("/mine")
@role_required("patient")
def mine():
    pid = session["user_id"]
    latest = MedicalHistory.latest(pid)
    versions = MedicalHistory.list_versions(pid)
    vid = request.args.get("version_id", type=int)
    selected = latest if vid is None else MedicalHistory.get_version(pid, vid)
    if vid is not None and selected is None:
        abort(404)
    return render_template(
        "patient/medical_history.html",
        latest=latest,
        versions=versions,
        selected=selected,
        read_only=vid is not None,
    )


@bp.post("/mine")
@role_required("patient")
def update_mine():
    values = {f: request.form.get(f, "").strip() for f in MedicalHistory.FIELDS}
    if any(len(v) > 2000 for v in values.values()):
        abort(400)
    vid = MedicalHistory.add_version(session["user_id"], session["user_id"], **values)
    flash(
        (
            "No changes to save."
            if vid is None
            else "Medical history saved as a new version."
        ),
        "info" if vid is None else "success",
    )
    return redirect(url_for("medical_history.mine"))


@bp.get("/patients")
@role_required("doctor")
def my_patients():
    return render_template(
        "doctor/my_patients.html",
        patients=MedicalHistory.list_patients(session["user_id"]),
    )


@bp.get("/patient/<int:patient_id>")
@role_required("doctor")
def doctor_view(patient_id):
    try:
        MedicalHistory.require_doctor_access(session["user_id"], patient_id)
    except MedicalHistoryAccessError:
        abort(403)
    versions = MedicalHistory.list_versions(patient_id)
    vid = request.args.get("version_id", type=int)
    selected = versions[0] if versions and vid is None else None
    if vid is not None:
        selected = MedicalHistory.get_version(patient_id, vid)
        if selected is None:
            abort(404)
    return render_template(
        "doctor/medical_history.html",
        patient_id=patient_id,
        versions=versions,
        selected=selected,
    )
