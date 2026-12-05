from datetime import date, datetime, timedelta
from flask import Blueprint, render_template, request, session, abort
from utils.auth import role_required          # member 2's @role_required decorator
from models.specialty import Specialty
from models.doctor import Doctor
from models.slot import Slot

bp = Blueprint("doctors", __name__)


@bp.route("/doctors")
@role_required("patient")
def search():
    """FR-6"""
    lang = session.get("lang", "en")
    specialties = Specialty.list_all(lang)
    specialty_id = request.args.get("specialty_id", type=int)
    doctors, selected = [], None
    if specialty_id and Specialty.exists(specialty_id):
        doctors = Doctor.search_by_specialty(specialty_id)
        selected = next((s["name"] for s in specialties if s["specialty_id"] == specialty_id), None)
    return render_template("patient/doctor_search.html", specialties=specialties,
                           specialty_id=specialty_id, selected=selected,
                           doctors=doctors, searched=bool(specialty_id), lang=lang)


@bp.route("/doctors/<int:doctor_id>")
@role_required("patient")
def view_profile(doctor_id):
    """FR-7"""
    doctor = Doctor.find_by_id(doctor_id)
    if doctor is None:
        abort(404)
    try:
        day = datetime.strptime(request.args.get("date", ""), "%Y-%m-%d").date()
    except ValueError:
        day = date.today()
    slots = Slot.find_available(doctor_id, day.isoformat())
    return render_template("patient/doctor_profile.html", doctor=doctor, slots=slots,
                           day=day, prev_day=day - timedelta(days=1),
                           next_day=day + timedelta(days=1), lang=session.get("lang", "en"))
