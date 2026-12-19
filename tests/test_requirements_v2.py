from collections import namedtuple
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from controllers.patient.doctor_search_controller import _parse_min_rating
from models.admin import Admin, StaffError
from models.doctor import Doctor
from models.patient import Patient, PatientProfileError
from models.prescription import Prescription

SpecialtyRow = namedtuple("SpecialtyRow", ["specialty_id", "name"])


def _login(client, user_id, role, name="Test User"):
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["role"] = role
        sess["lang"] = "en"
        sess["full_name"] = name
        sess["must_change_password"] = False


# --- FR-21 unit & route tests ---

def test_fr21_admin_cannot_deactivate_self():
    with pytest.raises(StaffError, match="err_self_deactivate"):
        Admin.set_user_active(5, False, actor_id=5)


def test_fr21_set_user_active_raises_when_missing():
    cur = MagicMock(rowcount=0)
    conn = MagicMock()
    conn.cursor.return_value = cur
    with patch("models.admin.db.get_connection", return_value=conn):
        with pytest.raises(LookupError):
            Admin.set_user_active(999, False, actor_id=1)
    conn.rollback.assert_called()
    conn.close.assert_called_once()


def test_fr21_admin_users_route_and_status_toggle(client):
    _login(client, 1, "admin", "System Admin")
    sample_users = [
        SimpleNamespace(
            user_id=2, full_name="Sara Ali", email="sara@clinic.test",
            role="patient", is_active=1, failed_attempts=0, locked_until=None,
        )
    ]
    with patch("controllers.admin.admin_staff_controller.Admin.list_users", return_value=sample_users):
        resp = client.get("/admin/users?role=patient&q=sara")
    assert resp.status_code == 200
    assert b"Sara Ali" in resp.data

    with (
        patch("controllers.admin.admin_staff_controller.Admin.set_user_active", return_value=True) as mock_set,
        patch("controllers.admin.admin_staff_controller.ActivityLogger.log") as mock_log,
    ):
        resp = client.post("/admin/users/2/status", data={"is_active": "0"})
    assert resp.status_code == 302
    mock_set.assert_called_once_with(2, False, 1)
    mock_log.assert_called_once_with(1, "user_deactivated", "user_id=2")

    with patch("controllers.admin.admin_staff_controller.Admin.set_user_active", side_effect=LookupError):
        resp = client.post("/admin/users/999/status", data={"is_active": "1"})
    assert resp.status_code == 404


# --- FR-22 unit & route tests ---

def test_fr22_activity_logs_builds_action_and_user_filters():
    with patch("models.admin.db.query", return_value=[]) as mock_query:
        Admin.activity_logs("2026-01-01", "2026-12-31", 50, action="login", user_query="sara")
    sql, params = mock_query.call_args[0]
    assert "l.action = ?" in sql
    assert "u.full_name LIKE ? OR u.email LIKE ?" in sql
    assert params == (50, "2026-01-01", "2026-12-31", "login", "%sara%", "%sara%")


def test_fr22_dashboard_and_export_forward_filters(client):
    _login(client, 1, "admin", "System Admin")
    sample_logs = [
        SimpleNamespace(
            log_id=7, created_at=datetime(2026, 12, 19, 12, 0, 0),
            full_name="Sara Ali", action="login", details="ok",
        )
    ]
    with (
        patch("controllers.admin.admin_staff_controller.Admin.appointment_stats", return_value={}),
        patch("controllers.admin.admin_staff_controller.Admin.user_counts", return_value=[]),
        patch("controllers.admin.admin_staff_controller.Admin.locked_users", return_value=[]),
        patch("controllers.admin.admin_staff_controller.Admin.activity_actions", return_value=["login", "logout"]),
        patch("controllers.admin.admin_staff_controller.Admin.activity_logs", return_value=sample_logs) as mock_logs,
    ):
        resp = client.get("/admin/dashboard?action=login&q=sara")
    assert resp.status_code == 200
    assert mock_logs.call_args.kwargs == {"action": "login", "user_query": "sara"}

    with (
        patch("controllers.admin.admin_staff_controller.Admin.activity_logs", return_value=sample_logs) as mock_export,
        patch("controllers.admin.admin_staff_controller.ActivityLogger.log"),
    ):
        resp = client.get("/admin/logs/export?action=login&q=sara")
    assert resp.status_code == 200
    assert b"Sara Ali,login,ok" in resp.data
    assert mock_export.call_args.kwargs == {"action": "login", "user_query": "sara"}


# --- FR-23 unit & route tests ---

@pytest.mark.parametrize("bad_name", ["", " ", "A", "X" * 101])
def test_fr23_validate_profile_rejects_bad_name(bad_name):
    with pytest.raises(PatientProfileError, match="err_profile_name"):
        Patient.validate_profile(bad_name, "01001234567")


@pytest.mark.parametrize("bad_phone", ["123", "abc-defg", "+()---++++", "1" * 21])
def test_fr23_validate_profile_rejects_bad_phone(bad_phone):
    with pytest.raises(PatientProfileError, match="err_profile_phone"):
        Patient.validate_profile("Sara Ali", bad_phone)


def test_fr23_validate_profile_accepts_blank_and_valid_phone():
    assert Patient.validate_profile("  Sara Ali  ", "") == ("Sara Ali", None)
    assert Patient.validate_profile("Sara Ali", "+20 100-123-4567") == ("Sara Ali", "+20 100-123-4567")


def test_fr23_profile_route_get_and_post(client):
    _login(client, 10, "patient", "Sara Ali")
    existing = SimpleNamespace(
        user_id=10, full_name="Sara Ali", email="sara@clinic.test", phone="01001234567", no_show_count=0
    )
    updated = SimpleNamespace(
        user_id=10, full_name="Sara Ahmed", email="sara@clinic.test", phone="01009998888", no_show_count=0
    )
    with patch("controllers.patient.patient_controller.Patient.find_by_id", return_value=existing):
        resp = client.get("/patient/profile")
    assert resp.status_code == 200
    assert b"sara@clinic.test" in resp.data

    with (
        patch("controllers.patient.patient_controller.Patient.find_by_id", return_value=existing),
        patch(
            "controllers.patient.patient_controller.Patient.update_profile",
            side_effect=PatientProfileError("err_profile_phone"),
        ),
    ):
        resp = client.post("/patient/profile", data={"full_name": "Sara Ahmed", "phone": "123"})
    assert resp.status_code == 400

    with (
        patch("controllers.patient.patient_controller.Patient.find_by_id", return_value=existing),
        patch("controllers.patient.patient_controller.Patient.update_profile", return_value=updated),
        patch("controllers.patient.patient_controller.ActivityLogger.log") as mock_log,
    ):
        resp = client.post("/patient/profile", data={"full_name": "Sara Ahmed", "phone": "01009998888"})
    assert resp.status_code == 302
    mock_log.assert_called_once_with(10, "profile_updated")
    with client.session_transaction() as sess:
        assert sess["full_name"] == "Sara Ahmed"


# --- FR-24 unit & route tests ---

def test_fr24_parse_min_rating_bounds():
    assert _parse_min_rating("4") == 4
    assert _parse_min_rating("0") is None
    assert _parse_min_rating("6") is None
    assert _parse_min_rating("abc") is None


def test_fr24_doctor_search_builds_filters_and_sort():
    with patch("models.doctor.db.query", return_value=[]) as mock_query:
        Doctor.search(specialty_id=2, name="Ahmed", min_rating=4, sort_by="rating")
    sql, params = mock_query.call_args[0]
    assert "specialty_id = ?" in sql
    assert "full_name LIKE ?" in sql
    assert "avg_rating IS NOT NULL AND avg_rating >= ?" in sql
    assert "avg_rating DESC" in sql
    assert params == (2, "%Ahmed%", 4.0)


def test_fr24_doctor_search_route_uses_advanced_filters(client):
    _login(client, 10, "patient", "Sara Ali")
    sample_doc = SimpleNamespace(
        doctor_id=3, full_name="Dr. Ahmed Hassan", bio="Cardiology specialist.",
        name_en="Cardiology", name_ar="القلب", avg_rating=4.8,
    )
    with (
        patch("controllers.patient.doctor_search_controller.Specialty.list_all", return_value=[SpecialtyRow(1, "Cardiology")]),
        patch("controllers.patient.doctor_search_controller.Doctor.search", return_value=[sample_doc]) as mock_search,
    ):
        resp = client.get("/doctors?q=Ahmed&min_rating=4&sort=rating")
    assert resp.status_code == 200
    assert b"Dr. Ahmed Hassan" in resp.data
    mock_search.assert_called_once_with(specialty_id=None, name="Ahmed", min_rating=4, sort_by="rating")


# --- FR-25 unit & route tests ---

def test_fr25_format_text_summary_with_and_without_notes():
    header = SimpleNamespace(
        prescription_id=12, issued_at=datetime(2026, 12, 19, 14, 30),
        doctor_name="Dr. Ahmed", patient_name="Sara Ali", notes="Take after meals.",
    )
    items = [SimpleNamespace(drug_name="Amoxicillin", dosage="500mg", frequency="3x daily", duration="7 days")]
    text = Prescription.format_text_summary({"header": header, "items": items})
    assert "Prescription #12" in text
    assert "Issued: 2026-12-19 14:30" in text
    assert "1. Amoxicillin - 500mg | 3x daily | 7 days" in text
    assert "Notes: Take after meals." in text

    header_no_notes = SimpleNamespace(**{**header.__dict__, "notes": ""})
    assert "Notes:" not in Prescription.format_text_summary({"header": header_no_notes, "items": items})


def test_fr25_download_route_enforces_rbac_and_returns_attachment(client):
    rx = {
        "header": SimpleNamespace(
            prescription_id=12, patient_id=10, doctor_id=3,
            issued_at=datetime(2026, 12, 19, 14, 30),
            doctor_name="Dr. Ahmed", patient_name="Sara Ali", notes="Hydrate well.",
        ),
        "items": [SimpleNamespace(drug_name="Paracetamol", dosage="500mg", frequency="2x daily", duration="3 days")],
    }
    _login(client, 99, "patient", "Other Patient")
    with patch("controllers.doctor.prescription_controller.Prescription.find_by_id", return_value=rx):
        assert client.get("/prescriptions/12/download").status_code == 403

    _login(client, 10, "patient", "Sara Ali")
    with patch("controllers.doctor.prescription_controller.Prescription.find_by_id", return_value=None):
        assert client.get("/prescriptions/404/download").status_code == 404

    with (
        patch("controllers.doctor.prescription_controller.Prescription.find_by_id", return_value=rx),
        patch("controllers.doctor.prescription_controller.ActivityLogger.log") as mock_log,
    ):
        resp = client.get("/prescriptions/12/download")
    assert resp.status_code == 200
    assert resp.headers["Content-Type"].startswith("text/plain")
    assert "prescription_12.txt" in resp.headers["Content-Disposition"]
    assert b"Paracetamol" in resp.data
    mock_log.assert_called_once_with(10, "prescription_downloaded", "prescription_id=12")
