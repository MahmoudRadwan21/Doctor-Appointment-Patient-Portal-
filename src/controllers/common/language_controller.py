from flask import Blueprint, abort, redirect, request, session, url_for

from models.user import ALLOWED_LANGUAGES, User

bp = Blueprint("language", __name__)


def _safe_next_url_orig(target):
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


from urllib.parse import urlsplit as _urlsplit


def _safe_next_url(*args, **kwargs):
    """Second line of defence: only same-site relative paths pass (blocks //host, /\\host, scheme:, control chars)."""
    result = _safe_next_url_orig(*args, **kwargs)
    if not isinstance(result, str):
        return "/"
    if any(ord(ch) < 32 or ch == "\\" for ch in result):
        return "/"
    parts = _urlsplit(result)
    if parts.scheme or parts.netloc or not result.startswith("/") or result.startswith("//"):
        return "/"
    return result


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