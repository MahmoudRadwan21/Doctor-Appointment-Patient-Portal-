from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from models.errors import AppointmentAccessError
from models.rating import Rating, RatingError
from utils.decorators import role_required
from utils.translation import t

bp = Blueprint("rating", __name__)


@bp.route("/ratings")
@role_required("patient")
def index():
    return render_template(
        "patient/ratings.html",
        appointments=Rating.list_for_patient(session["user_id"]),
    )


@bp.route("/ratings/<int:appointment_id>", methods=["POST"])
@role_required("patient")
def submit(appointment_id):
    try:
        Rating.submit(
            appointment_id,
            session["user_id"],
            request.form.get("score"),
            request.form.get("comment"),
        )
    except LookupError:
        abort(404)
    except AppointmentAccessError:
        abort(403)
    except RatingError as error:
        flash(t(str(error)), "error")
    else:
        flash(t("rating_thanks"), "success")
    return redirect(url_for("rating.index"))
