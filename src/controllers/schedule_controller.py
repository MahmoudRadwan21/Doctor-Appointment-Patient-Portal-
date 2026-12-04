from datetime import date, time

from flask import (Blueprint, flash, redirect, render_template,
                   request, session, url_for)

from models.slot import Slot
from utils.decorators import role_required

schedule_bp = Blueprint("schedule", __name__, url_prefix="/doctor/schedule")


@schedule_bp.get("/")
@role_required("doctor")
def view():
    try:
        day = date.fromisoformat(request.args.get("date", ""))
    except ValueError:
        day = date.today()
    slots = Slot.find_available(session["user_id"], day)
    return render_template("doctor/schedule.html", day=day, slots=slots)


@schedule_bp.post("/generate")
@role_required("doctor")
def generate():
    day_text = request.form.get("date", "")
    try:
        created, skipped = Slot.generate(
            session["user_id"],
            date.fromisoformat(day_text),
            time.fromisoformat(request.form.get("start", "")),
            time.fromisoformat(request.form.get("end", "")))
        flash(f"{created} slots created, {skipped} skipped", "success")
    except ValueError as error:
        flash(str(error), "error")
    return redirect(url_for("schedule.view", date=day_text))


@schedule_bp.post("/<int:slot_id>/<any(block, release):action>")
@role_required("doctor")
def change(slot_id, action):
    change_slot = Slot.block if action == "block" else Slot.release
    if not change_slot(slot_id, session["user_id"]):
        flash("This slot cannot be changed", "error")
    return redirect(url_for("schedule.view", date=request.form.get("date")))