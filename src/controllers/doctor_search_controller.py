
from datetime import date, datetime
from flask import Blueprint, render_template, request, session, abort
from utils.decorators import role_required
from models.specialty import Specialty
from models.doctor import Doctor
from models.slot import Slot

bp = Blueprint("doctor_search", __name__)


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
        selected = next(
            (s[1] for s in specialties if s[0] == specialty_id),
            None
        )

    return render_template(
        "patient/doctor_search.html",
        specialties=specialties,
        specialty_id=specialty_id,
        selected=selected,
        doctors=doctors,
        searched=bool(specialty_id),
        lang=lang
    )


@bp.route("/doctors/<int:doctor_id>")
@role_required("patient")
def view_profile(doctor_id):
    """FR-7"""
    doctor = Doctor.find_by_id(doctor_id)

    if doctor is None:
        abort(404)

    try:
        day = datetime.strptime(
            request.args.get("date", ""),
            "%Y-%m-%d"
        ).date()
    except ValueError:
        day = date.today()

    slots = Slot.find_available(doctor_id, day)

    return render_template(
        "patient/doctor_profile.html",
        doctor=doctor,
        doctor_id=doctor_id,
        slots=slots,
        day=day,
        date=day,
        lang=session.get("lang", "en")
    )
