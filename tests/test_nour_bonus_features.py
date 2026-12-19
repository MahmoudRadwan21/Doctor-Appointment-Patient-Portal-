from src.patterns.appointment_filter_strategy import (
    AppointmentFilterContext,
    DateFilterStrategy,
    DateRangeFilterStrategy,
    StatusFilterStrategy,
)
from src.patterns.appointment_pdf_exporter import AppointmentPDFExporter


SAMPLE_APPOINTMENTS = [
    {
        "appointment_date": "2026-05-01",
        "doctor_name": "Dr. Ahmed Hassan",
        "specialty": "Cardiology",
        "appointment_type": "Consultation",
        "status": "Completed",
    },
    {
        "appointment_date": "2026-05-10",
        "doctor_name": "Dr. Sara Ali",
        "specialty": "Dermatology",
        "appointment_type": "Follow-up",
        "status": "Scheduled",
    },
    {
        "appointment_date": "2026-05-20",
        "doctor_name": "Dr. Omar Khaled",
        "specialty": "Orthopedics",
        "appointment_type": "Consultation",
        "status": "Cancelled",
    },
]


def test_fr24_filter_by_exact_date():
    ctx = AppointmentFilterContext(DateFilterStrategy())
    result = ctx.execute_filter(SAMPLE_APPOINTMENTS, "2026-05-10")
    assert len(result) == 1
    assert result[0]["doctor_name"] == "Dr. Sara Ali"


def test_fr24_filter_by_date_range():
    ctx = AppointmentFilterContext(DateRangeFilterStrategy())
    result = ctx.execute_filter(
        SAMPLE_APPOINTMENTS, {"start_date": "2026-05-01", "end_date": "2026-05-15"}
    )
    assert len(result) == 2


def test_fr24_filter_by_status():
    ctx = AppointmentFilterContext(StatusFilterStrategy())
    result = ctx.execute_filter(SAMPLE_APPOINTMENTS, "Completed")
    assert len(result) == 1
    assert result[0]["status"] == "Completed"


def test_fr25_export_appointments_pdf():
    exporter = AppointmentPDFExporter()
    pdf_bytes = exporter.export(SAMPLE_APPOINTMENTS, patient_name="Nour")
    assert isinstance(pdf_bytes, bytes)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 500
