import re
from datetime import date

from flask import (
    Blueprint, current_app, flash, redirect, render_template, request, session, url_for,
)
from werkzeug.security import check_password_hash

from models.activity_logger import ActivityLogger
from models.email_sender import send_password_reset_email
from models.errors import InvalidResetTokenError
from models.password_reset_token import PasswordResetToken
from models.user import (
    AccountInactiveError, AccountLockedError, EmailAlreadyUsedError,
    InvalidCredentialsError, User,
)
from utils.decorators import role_required
from utils.translation import t

bp = Blueprint("auth", __name__)


ROLE_HOME = {
    "patient": "patient.dashboard",
    "doctor": "schedule.view",
    "receptionist": "receptionist.appointment_list",
    "admin": "admin.dashboard",
}

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_PATTERN = re.compile(r"^[0-9+\-\s]{6,20}$")
MAX_NAME = 100
MAX_EMAIL = 255
GENDERS = ("Male", "Female")


def start_session(user):
    session.clear()
    session["user_id"] = user.user_id
    session["role"] = user.role
    session["lang"] = user.preferred_language or "en"
    session["full_name"] = user.full_name
    session["must_change_password"] = bool(user.must_change_password)
    session.permanent = True  # idle timeout = PERMANENT_SESSION_LIFETIME


def parse_birth_date(text):
    try:
        value = date.fromisoformat(text)
    except ValueError:
        return None
    if value > date.today() or value.year < 1900:
        return None
    return value


def read_birth_date(form):
    # Old single-field form still works (the existing tests post date_of_birth).
    if "date_of_birth" in form:
        return parse_birth_date(form.get("date_of_birth", ""))
    day = form.get("birth_day", "").strip()
    month = form.get("birth_month", "").strip()
    year = form.get("birth_year", "").strip()
    for part in (day, month, year):
        if not part.isdecimal():
            return None
    if len(day) > 2 or len(month) > 2 or len(year) != 4:
        return None
    return parse_birth_date(f"{int(year):04d}-{int(month):02d}-{int(day):02d}")


def validate_registration(form):
    errors = {}
    full_name = form.get("full_name", "").strip()
    email = form.get("email", "").strip()
    phone = form.get("phone", "").strip()

    if not full_name or len(full_name) > MAX_NAME:
        errors["full_name"] = t("err_required")
    if len(email) > MAX_EMAIL or not EMAIL_PATTERN.match(email):
        errors["email"] = t("err_invalid_email")
    if phone and not PHONE_PATTERN.match(phone):
        errors["phone"] = t("err_invalid_phone")

    birth_date = read_birth_date(form)
    if birth_date is None:
        errors["date_of_birth"] = t("err_invalid_date")
    if form.get("gender") not in GENDERS:
        errors["gender"] = t("err_required")

    password_error = User.check_password_rules(
        form.get("password", ""), form.get("confirm_password", "")
    )
    if password_error:
        errors["password"] = t("err_" + password_error)

    if form.get("consent") != "on":
        errors["consent"] = t("err_consent")
    return errors, birth_date


@bp.route("/")
@role_required("patient", "doctor", "receptionist", "admin")
def home():
    if session.get("must_change_password"):
        return redirect(url_for("auth.change_password"))
    role = session["role"]
    endpoint = ROLE_HOME.get(role)
    if endpoint in current_app.view_functions:
        return redirect(url_for(endpoint))
    return render_template("auth/home.html", name=session.get("full_name", ""), role=role)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("auth.home"))
    if request.method == "GET":
        return render_template("auth/login.html", email="")

    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")
    if not email or not password:
        flash(t("err_required"), "error")
        return render_template("auth/login.html", email=email)

    try:
        user = User.authenticate(email, password)
    except InvalidCredentialsError:
        flash(t("err_invalid_credentials"), "error")
    except AccountLockedError as error:
        flash(t("err_account_locked", seconds=error.seconds), "error")
    except AccountInactiveError:
        flash(t("err_account_inactive"), "error")
    else:
        start_session(user)
        if session["must_change_password"]:
            flash(t("msg_must_change_password"), "warning")
            return redirect(url_for("auth.change_password"))
        return redirect(url_for("auth.home"))
    return render_template("auth/login.html", email=email)


@bp.route("/logout", methods=["POST"])
def logout():
    user_id = session.get("user_id")
    lang = session.get("lang", "en")
    if user_id:
        ActivityLogger.log(user_id, "logout")
    session.clear()
    session["lang"] = lang
    flash(t("msg_logged_out"), "success")
    return redirect(url_for("auth.login"))


@bp.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("auth.home"))
    if request.method == "GET":
        return render_template("auth/register.html", form={}, errors={})

    form = request.form
    errors, birth_date = validate_registration(form)
    if not errors:
        try:
            User.register_patient(
                form["full_name"].strip(),
                form["email"].strip(),
                form["password"],
                form.get("phone", "").strip() or None,
                birth_date,
                form["gender"],
            )
        except EmailAlreadyUsedError:
            errors["email"] = t("err_email_used")
        else:
            flash(t("msg_registered"), "success")
            return redirect(url_for("auth.login"))
    return render_template("auth/register.html", form=form, errors=errors)


@bp.route("/forgot-password", methods=["GET", "POST"])
def request_reset():
    if "user_id" in session:
        return redirect(url_for("auth.home"))
    if request.method == "GET":
        return render_template("auth/forgot_password.html", email="")

    email = request.form.get("email", "").strip()
    if len(email) > MAX_EMAIL or not EMAIL_PATTERN.match(email):
        flash(t("err_invalid_email"), "error")
        return render_template("auth/forgot_password.html", email=email)

    user = User.find_by_email(email)
    if user is not None and user.is_active:
        raw_token = PasswordResetToken.generate(user.user_id)
        reset_url = _reset_link(raw_token)
        mail_config = {
            "MAIL_ENABLED": current_app.config.get("MAIL_ENABLED", False),
            "MAIL_HOST": current_app.config.get("MAIL_HOST", ""),
            "MAIL_PORT": current_app.config.get("MAIL_PORT", 587),
            "MAIL_USERNAME": current_app.config.get("MAIL_USERNAME", ""),
            "MAIL_PASSWORD": current_app.config.get("MAIL_PASSWORD", ""),
            "MAIL_FROM": current_app.config.get("MAIL_FROM", "noreply@clinicportal.local"),
            "MAIL_USE_TLS": current_app.config.get("MAIL_USE_TLS", True),
        }
        send_password_reset_email(user.email, reset_url, mail_config, debug=current_app.debug)
        ActivityLogger.log(user.user_id, "password_reset_requested")

    flash(t("msg_reset_sent"), "success")
    return redirect(url_for("auth.login"))


@bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    if request.method == "GET":
        if PasswordResetToken.validate(token) is None:
            flash(t("err_reset_invalid"), "error")
            return redirect(url_for("auth.request_reset"))
        return render_template("auth/reset_password.html", token=token)

    new_password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")
    password_error = User.check_password_rules(new_password, confirm_password)
    if password_error:
        flash(t("err_" + password_error), "error")
        return render_template("auth/reset_password.html", token=token)

    try:
        PasswordResetToken.consume_and_reset_password(token, new_password)
    except InvalidResetTokenError:
        flash(t("err_reset_invalid"), "error")
        return redirect(url_for("auth.request_reset"))

    lang = session.get("lang", "en")
    session.clear()
    session["lang"] = lang
    flash(t("msg_password_reset"), "success")
    return redirect(url_for("auth.login"))


@bp.route("/change-password", methods=["GET", "POST"])
@role_required("patient", "doctor", "receptionist", "admin")
def change_password():
    forced = bool(session.get("must_change_password"))
    if request.method == "GET":
        return render_template("auth/change_password.html", forced=forced)

    current_password = request.form.get("current_password", "")
    new_password = request.form.get("new_password", "")
    confirm_password = request.form.get("confirm_password", "")

    if not current_password or not new_password or not confirm_password:
        flash(t("err_required"), "error")
        return render_template("auth/change_password.html", forced=forced)

    user = User.find_by_id(session["user_id"])
    if user is None or not user.is_active:
        lang = session.get("lang", "en")
        session.clear()
        session["lang"] = lang
        flash(t("err_account_inactive"), "error")
        return redirect(url_for("auth.login"))

    if not check_password_hash(user.password_hash, current_password):
        flash(t("err_current_password"), "error")
        return render_template("auth/change_password.html", forced=forced)

    password_error = User.check_password_rules(new_password, confirm_password)
    if password_error:
        flash(t("err_" + password_error), "error")
        return render_template("auth/change_password.html", forced=forced)

    if new_password == current_password:
        flash(t("err_same_password"), "error")
        return render_template("auth/change_password.html", forced=forced)

    User.change_password(user.user_id, new_password)
    session["must_change_password"] = False
    session.pop("csrf_token", None)
    flash(t("msg_password_changed"), "success")
    return redirect(url_for("auth.home"))


def _reset_link(raw_token):
    """Build the reset URL from PUBLIC_BASE_URL so a forged Host header cannot poison the e-mailed link."""
    from flask import current_app, url_for
    base = (current_app.config.get("PUBLIC_BASE_URL") or "").rstrip("/")
    if base:
        return base + url_for("auth.reset_password", token=raw_token)
    return url_for("auth.reset_password", token=raw_token, _external=True)
