from datetime import date, datetime
from flask import Blueprint, render_template, request, session, abort
from utils.decorators import role_required
from models.specialty import Specialty
from models.doctor import Doctor
from models.slot import Slot

bp = Blueprint("doctor_search", __name__)


def _parse_min_rating(raw_value):
    try:
        value = int(raw_value)
    except (TypeError, ValueError):
        return None
    return value if 1 <= value <= 5 else None


@bp.route("/doctors")
@role_required("patient")
def search():
    """FR-6 & FR-24: search doctors by specialty, name, minimum rating, and sort order."""
    lang = session.get("lang", "en")
    specialties = Specialty.list_all(lang)
    specialty_id = request.args.get("specialty_id", type=int)
    q = (request.args.get("q") or "").strip()
    min_rating = _parse_min_rating(request.args.get("min_rating"))
    sort_by = request.args.get("sort", "name")
    if sort_by not in ("name", "rating"):
        sort_by = "name"

    doctors, selected = [], None
    searched = bool(specialty_id or q or min_rating is not None)

    if searched:
        if specialty_id and Specialty.exists(specialty_id):
            selected = next((s[1] for s in specialties if s[0] == specialty_id), None)
        if specialty_id and not q and min_rating is None and sort_by == "name":
            if selected is not None:
                doctors = Doctor.search_by_specialty(specialty_id)
        elif not specialty_id or selected is not None:
            doctors = Doctor.search(
                specialty_id=specialty_id or None,
                name=q or None,
                min_rating=min_rating,
                sort_by=sort_by,
            )

    return render_template(
        "patient/doctor_search.html",
        specialties=specialties,
        specialty_id=specialty_id,
        selected=selected,
        q=q,
        min_rating=min_rating,
        sort_by=sort_by,
        doctors=doctors,
        searched=searched,
        lang=lang,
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
