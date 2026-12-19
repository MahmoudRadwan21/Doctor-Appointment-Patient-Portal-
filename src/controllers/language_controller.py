from flask import Blueprint, abort, redirect, request, session, url_for

from models.user import ALLOWED_LANGUAGES, User

bp = Blueprint("language", __name__)


def _safe_next_url(target):
    if (
        not target
        or not target.startswith("/")
        or target.startswith("//")
        or "\\" in target
        or "\r" in target
        or "\n" in target
    ):
        return url_for("auth.home")
    return target


@bp.route("/language", methods=["POST"])
def switch():
    lang = request.form.get("lang", "").strip().lower()
    if lang not in ALLOWED_LANGUAGES:
        abort(400)
    session["lang"] = lang
    user_id = session.get("user_id")
    if user_id:
        User.set_preferred_language(user_id, lang)
    return redirect(_safe_next_url(request.form.get("next", "")))