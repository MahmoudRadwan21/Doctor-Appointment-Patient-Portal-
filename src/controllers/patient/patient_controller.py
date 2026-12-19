from flask import Blueprint, render_template
from utils.decorators import role_required

bp = Blueprint("patient", __name__, url_prefix="/patient")


@bp.route("/dashboard")
@role_required("patient")
def dashboard():
    return render_template("patient/dashboard.html")
