from flask import (
    Blueprint, abort, flash, redirect, render_template, request, session, url_for,
)

from models.notification import Notification
from utils.translation import t

bp = Blueprint("notification", __name__, url_prefix="/notifications")


@bp.before_request
def require_login():
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))


@bp.get("")
def inbox():
    """FR-20: display the signed-in user's notification inbox."""
    current_filter = request.args.get("filter", "all").strip().lower()
    if current_filter not in ("all", "unread"):
        abort(400)

    user_id = session["user_id"]
    notifications = Notification.list_for_user(
        user_id, unread_only=(current_filter == "unread")
    )
    unread_count = Notification.count_unread(user_id)
    return render_template(
        "notifications/index.html",
        notifications=notifications,
        unread_count=unread_count,
        current_filter=current_filter,
    )


@bp.post("/<int:notification_id>/read")
def mark_read(notification_id):
    """FR-20: mark a single notification as read (owner only)."""
    try:
        Notification.mark_read(notification_id, session["user_id"])
    except LookupError:
        abort(404)
    except PermissionError:
        abort(403)

    current_filter = request.form.get("filter", "all").strip().lower()
    if current_filter not in ("all", "unread"):
        current_filter = "all"
    return redirect(url_for("notification.inbox", filter=current_filter))


@bp.post("/read-all")
def mark_all_read():
    """FR-20: mark all unread notifications for the signed-in user as read."""
    Notification.mark_all_read(session["user_id"])
    flash(t("notif_marked_all"), "success")
    return redirect(url_for("notification.inbox"))