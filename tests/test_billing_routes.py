from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from models.errors import AppointmentAccessError
from models.invoice import InvoiceError


def _login(client, user_id=20, role="patient"):
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["role"] = role
        sess["lang"] = "en"
        sess["full_name"] = "Test User"
        sess["must_change_password"] = False


def _sample_invoice(status="Unpaid"):
    header = SimpleNamespace(
        invoice_id=7,
        appointment_id=5,
        patient_id=20,
        doctor_id=30,
        patient_name="Ali Patient",
        doctor_name="Dr. Sara Ali",
        start_time=datetime(2026, 12, 20, 14, 30),
        status=status,
        total_amount=Decimal("250.00"),
    )
    items = [
        SimpleNamespace(
            description="Consultation",
            quantity=1,
            unit_price=Decimal("250.00"),
            line_total=Decimal("250.00"),
        )
    ]
    return {"header": header, "items": items}


def test_patient_invoice_list(client):
    _login(client, user_id=20, role="patient")
    row = SimpleNamespace(
        invoice_id=7,
        appointment_id=5,
        doctor_name="Dr. Sara Ali",
        issued_at=datetime(2026, 12, 19, 10, 0),
        total_amount=Decimal("250.00"),
        status="Unpaid",
    )
    with patch(
        "controllers.billing.billing_controller.Invoice.list_for_patient",
        return_value=[row],
    ) as mock_list:
        resp = client.get("/billing/invoices")
    assert resp.status_code == 200
    assert b"Dr. Sara Ali" in resp.data
    mock_list.assert_called_once_with(20)

    with patch(
        "controllers.billing.billing_controller.Invoice.list_for_patient",
        return_value=[],
    ):
        resp_empty = client.get("/billing/invoices")
    assert resp_empty.status_code == 200
    assert b"No invoices found." in resp_empty.data


def test_invoice_view_paths_and_fixed_select(client):
    _login(client, user_id=99, role="receptionist")
    with patch(
        "controllers.billing.billing_controller.Invoice.find_for_user",
        return_value=_sample_invoice(status="Paid"),
    ):
        resp = client.get("/billing/invoices/7")
    assert resp.status_code == 200
    assert b"Consultation" in resp.data
    assert b'<option value="Paid" selected>Paid</option>' in resp.data

    with patch(
        "controllers.billing.billing_controller.Invoice.find_for_user",
        side_effect=AppointmentAccessError(),
    ):
        assert client.get("/billing/invoices/7").status_code == 403

    with patch(
        "controllers.billing.billing_controller.Invoice.find_for_user",
        return_value=None,
    ):
        assert client.get("/billing/invoices/7").status_code == 404


def test_create_form_renders_post_action(client):
    _login(client, user_id=99, role="receptionist")
    appt = SimpleNamespace(
        appointment_id=5,
        patient_name="Ali Patient",
        doctor_name="Dr. Sara Ali",
    )
    with patch(
        "controllers.billing.billing_controller.InvoiceRepository.appointment_summary",
        return_value=appt,
    ):
        resp = client.get("/billing/appointments/5/new")
    assert resp.status_code == 200
    assert b'action="/billing/appointments/5"' in resp.data

    with patch(
        "controllers.billing.billing_controller.InvoiceRepository.appointment_summary",
        return_value=None,
    ):
        assert client.get("/billing/appointments/999/new").status_code == 404


def test_create_invoice_paths(client):
    _login(client, user_id=99, role="receptionist")

    with patch(
        "controllers.billing.billing_controller.Invoice.create",
        return_value=7,
    ) as mock_create:
        resp = client.post(
            "/billing/appointments/5",
            data={"description": ["Visit", " "], "quantity": ["2", " "], "unit_price": ["125", " "]},
        )
    assert resp.status_code == 302
    assert "/billing/invoices/7" in resp.headers["Location"]
    mock_create.assert_called_once_with(
        5, 99, [{"description": "Visit", "quantity": "2", "unit_price": "125"}]
    )

    with patch(
        "controllers.billing.billing_controller.Invoice.create",
        side_effect=InvoiceError("billing_invalid_items"),
    ) as mock_create:
        resp = client.post(
            "/billing/appointments/5",
            data={"description": ["Visit", "Lab"], "quantity": ["1"], "unit_price": ["10"]},
        )
    assert resp.status_code == 302
    assert "/billing/appointments/5/new" in resp.headers["Location"]
    mock_create.assert_called_once_with(5, 99, [])
    with client.session_transaction() as sess:
        assert any("valid invoice items" in msg for _, msg in sess.get("_flashes", []))

    with patch(
        "controllers.billing.billing_controller.Invoice.create",
        side_effect=LookupError,
    ):
        assert client.post("/billing/appointments/999").status_code == 404

    with patch(
        "controllers.billing.billing_controller.Invoice.create",
        side_effect=InvoiceError("billing_cancelled_appointment"),
    ):
        resp = client.post("/billing/appointments/5")
    assert resp.status_code == 302
    with client.session_transaction() as sess:
        assert any("cancelled appointment" in msg.lower() for _, msg in sess.get("_flashes", []))


def test_change_status_paths(client):
    _login(client, user_id=99, role="receptionist")

    with patch("controllers.billing.billing_controller.Invoice.update_status") as mock_upd:
        resp = client.post("/billing/invoices/7/status", data={"status": "Paid"})
    assert resp.status_code == 302
    assert "/billing/invoices/7" in resp.headers["Location"]
    mock_upd.assert_called_once_with(7, "Paid")

    with patch(
        "controllers.billing.billing_controller.Invoice.update_status",
        side_effect=LookupError,
    ):
        assert client.post("/billing/invoices/999/status", data={"status": "Paid"}).status_code == 404

    with patch(
        "controllers.billing.billing_controller.Invoice.update_status",
        side_effect=InvoiceError("billing_invalid_status"),
    ):
        resp = client.post("/billing/invoices/7/status", data={"status": "Refunded"})
    assert resp.status_code == 302
    with client.session_transaction() as sess:
        assert any("Paid or Unpaid" in msg for _, msg in sess.get("_flashes", []))
