# Admin pages: dashboard (target of ROLE_HOME) + FR-2 staff creation.
from flask import Blueprint, render_template, request, session, flash, redirect, url_for
from utils.decorators import role_required
from models.activity_logger import ActivityLogger
from models.admin import Admin, StaffError
from models.specialty import Specialty

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/dashboard")
@role_required("admin")
def dashboard():
    return render_template("admin/dashboard.html")


@bp.route("/staff/new", methods=["GET", "POST"])
@role_required("admin")
def create_staff():
    """FR-2 (CSRF is checked by app.before_request)"""
    lang = session.get("lang", "en")
    specialties = Specialty.list_all(lang)
    if request.method == "POST":
        f = request.form
        try:
            user_id, temp_pw = Admin.create_staff(
                f.get("full_name"), f.get("email"), f.get("role"),
                f.get("specialty_id", type=int), f.get("bio"))
        except StaffError as e:
            flash(str(e), "error")
            return render_template("admin/create_staff.html", specialties=specialties, form=f), 400
        ActivityLogger.log(session["user_id"], "staff_created", f"user_id={user_id}")
        flash(f"Account created. Temporary password (shown once): {temp_pw}", "success")
        return redirect(url_for("admin.create_staff"))
    return render_template("admin/create_staff.html", specialties=specialties, form={})
