import os

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for

from models.profile_picture import ProfilePicture, ProfilePictureError

bp = Blueprint("profile_picture", __name__)


def _upload_dir():
    return os.path.join(current_app.static_folder, "uploads", "profile_pictures")


@bp.route("/profile/picture")
def view():
    if "user_id" not in session:
        return redirect(url_for("auth.login"))
    picture = ProfilePicture.get_picture(session["user_id"])
    return render_template("common/profile_picture.html", picture=picture)


@bp.route("/profile/picture/upload", methods=["POST"])
def upload():
    if "user_id" not in session:
        return redirect(url_for("auth.login"))
    file_storage = request.files.get("picture")
    if file_storage is None or not file_storage.filename:
        flash("Please choose an image file to upload.", "error")
        return redirect(url_for("profile_picture.view"))

    try:
        ProfilePicture.save_picture(
            session["user_id"],
            file_storage.filename,
            file_storage.read(),
            _upload_dir(),
        )
    except ProfilePictureError as error:
        flash(str(error), "error")
    else:
        flash("Profile picture updated successfully.", "success")
    return redirect(url_for("profile_picture.view"))


@bp.route("/profile/picture/remove", methods=["POST"])
def remove():
    if "user_id" not in session:
        return redirect(url_for("auth.login"))
    ProfilePicture.remove_picture(session["user_id"], static_root=current_app.static_folder)
    flash("Profile picture removed.", "success")
    return redirect(url_for("profile_picture.view"))