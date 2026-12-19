import re
from datetime import date

from flask import (
    Blueprint, current_app, flash, redirect, render_template, request, session, url_for,
)

from models.activity_logger import ActivityLogger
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
    session["lang"] = user.preferred_language
    session["full_name"] = user.full_name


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
@bp.route("/lang/<code>")
def switch_lang(code):
    if code in ("en", "ar"):
        session["lang"] = code
    return redirect(request.referrer or url_for("auth.home"))

