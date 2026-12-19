from flask import Blueprint, abort, flash, redirect, render_template, session, url_for

from models.favorite_doctor import FavoriteDoctor, FavoriteDoctorError
from utils.decorators import role_required

bp = Blueprint("favorite", __name__)


@bp.route("/favorites")
@role_required("patient")
def list_favorites():
    favorites = FavoriteDoctor.list_favorites(session["user_id"])
    return render_template("patient/favorites.html", favorites=favorites)


@bp.route("/favorites/add/<int:doctor_id>", methods=["POST"])
@role_required("patient")
def add_favorite(doctor_id):
    try:
        added = FavoriteDoctor.add_favorite(session["user_id"], doctor_id)
    except LookupError:
        abort(404)
    except FavoriteDoctorError as error:
        flash(str(error), "error")
    else:
        if added:
            flash("Doctor added to your favorites.", "success")
        else:
            flash("Doctor is already in your favorites.", "info")
    return redirect(url_for("favorite.list_favorites"))


@bp.route("/favorites/remove/<int:doctor_id>", methods=["POST"])
@role_required("patient")
def remove_favorite(doctor_id):
    try:
        FavoriteDoctor.remove_favorite(session["user_id"], doctor_id)
    except FavoriteDoctorError as error:
        flash(str(error), "error")
    else:
        flash("Doctor removed from your favorites.", "success")
    return redirect(url_for("favorite.list_favorites"))