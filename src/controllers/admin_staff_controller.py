import csv
import io
from datetime import datetime

from flask import Blueprint, Response, flash, redirect, render_template, request, session, url_for

from models.activity_logger import ActivityLogger
from models.admin import Admin, StaffError
from models.specialty import Specialty
from utils.decorators import role_required
from utils.translation import t

bp = Blueprint("admin", __name__, url_prefix="/admin")


def parse_day(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date().isoformat()
    except (TypeError, ValueError):
        return None


def safe_cell(value):
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


@bp.route("/dashboard")
@role_required("admin")
def dashboard():
    start = parse_day(request.args.get("start"))
    end = parse_day(request.args.get("end"))
    return render_template(
        "admin/dashboard.html",
        stats=Admin.appointment_stats(),
        users=Admin.user_counts(),
        logs=Admin.activity_logs(start, end, 100),
        locked=Admin.locked_users(),
        start=start or "",
        end=end or "",
    )


@bp.route("/logs/export")
@role_required("admin")
def export_logs():
    rows = Admin.activity_logs(
        parse_day(request.args.get("start")),
        parse_day(request.args.get("end")),
        100000,
    )
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["log_id", "time", "user", "action", "details"])
    for row in rows:
        writer.writerow([
            row.log_id,
            row.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            safe_cell(row.full_name),
            safe_cell(row.action),
            safe_cell(row.details),
        ])
    ActivityLogger.log(session["user_id"], "logs_exported")
    return Response(
        "\ufeff" + buffer.getvalue(),
        content_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=activity_log.csv"},
    )


@bp.route("/users/<int:user_id>/unlock", methods=["POST"])
@role_required("admin")
def unlock_user(user_id):
    Admin.unlock_user(user_id)
    ActivityLogger.log(session["user_id"], "account_unlocked", f"user_id={user_id}")
    flash(t("account_unlocked"), "success")
    return redirect(url_for("admin.dashboard"))


@bp.route("/staff/new", methods=["GET", "POST"])
@role_required("admin")
def create_staff():
    specialties = Specialty.list_all(session.get("lang", "en"))
    if request.method == "POST":
        form = request.form
        try:
            user_id, temp_password = Admin.create_staff(
                form.get("full_name"),
                form.get("email"),
                form.get("role"),
                form.get("specialty_id", type=int),
                form.get("bio"),
            )
        except StaffError as error:
            flash(str(error), "error")
            return render_template("admin/create_staff.html", specialties=specialties, form=form), 400
        ActivityLogger.log(session["user_id"], "staff_created", f"user_id={user_id}")
        flash(t("staff_created", password=temp_password), "success")
        return redirect(url_for("admin.create_staff"))
    return render_template("admin/create_staff.html", specialties=specialties, form={})
