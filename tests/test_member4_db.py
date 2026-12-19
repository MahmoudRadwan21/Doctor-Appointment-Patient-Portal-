import uuid
from datetime import datetime, timedelta

import pytest

from app import create_app
from models import db
from models.appointment import Appointment
from models.errors import InvalidStateError
from models.medical_history import MedicalHistory
from test_booking import insert, new_user


def new_patient():
    user_id = new_user("patient")
    db.execute(
        "INSERT INTO patients (user_id, date_of_birth, gender, consent_at) "
        "VALUES (?, '2000-01-01', 'Male', SYSDATETIME())",
        (user_id,),
    )
    return user_id


@pytest.fixture
def data():
    name = uuid.uuid4().hex
    specialty = insert(
        "INSERT INTO specialties (name_en, name_ar) "
        "OUTPUT INSERTED.specialty_id VALUES (?, ?)",
        (name, name),
    )
    doctors = [new_user("doctor"), new_user("doctor")]
    for doctor in doctors:
        db.execute(
            "INSERT INTO doctors (user_id, specialty_id) VALUES (?, ?)",
            (doctor, specialty),
        )
    patients = [new_patient(), new_patient()]

    yield {
        "doctor": doctors[0],
        "other_doctor": doctors[1],
        "patient": patients[0],
        "other_patient": patients[1],
    }

    for patient in patients:
        db.execute(
            "DELETE FROM medical_history_versions WHERE patient_id = ?", (patient,)
        )
        db.execute("DELETE FROM appointments WHERE patient_id = ?", (patient,))
    for doctor in doctors:
        db.execute("DELETE FROM slots WHERE doctor_id = ?", (doctor,))
    for user_id in doctors + patients:
        db.execute("DELETE FROM notifications WHERE user_id = ?", (user_id,))
        db.execute("DELETE FROM activity_logs WHERE user_id = ?", (user_id,))
        db.execute("DELETE FROM patients WHERE user_id = ?", (user_id,))
        db.execute("DELETE FROM doctors WHERE user_id = ?", (user_id,))
        db.execute("DELETE FROM users WHERE user_id = ?", (user_id,))
    db.execute("DELETE FROM specialties WHERE specialty_id = ?", (specialty,))


def make_appointment(data, hours_from_now):
    start = (datetime.now() + timedelta(hours=hours_from_now)).replace(microsecond=0)
    slot_id = insert(
        "INSERT INTO slots (doctor_id, start_time, end_time, status) "
        "OUTPUT INSERTED.slot_id VALUES (?, ?, ?, 'Booked')",
        (data["doctor"], start, start + timedelta(minutes=30)),
    )
    appointment_id = insert(
        "INSERT INTO appointments (patient_id, slot_id, type) "
        "OUTPUT INSERTED.appointment_id VALUES (?, ?, 'Online')",
        (data["patient"], slot_id),
    )
    return appointment_id, slot_id


def status_of(appointment_id):
    return Appointment.cancellation_details(appointment_id).status


def slot_status(slot_id):
    return db.query("SELECT status FROM slots WHERE slot_id = ?", (slot_id,))[0].status


def client_for(user_id, role):
    client = create_app("testing").test_client()
    with client.session_transaction() as session:
        session.update(user_id=user_id, role=role, csrf_token="token")
    return client


def post_cancel(client, appointment_id, **fields):
    return client.post(
        f"/appointments/{appointment_id}/cancel", data={"csrf_token": "token", **fields}
    )


def test_cancel_more_than_24_hours_before(data):
    appointment_id, slot_id = make_appointment(data, 48)

    Appointment.cancel(appointment_id, data["patient"])

    assert status_of(appointment_id) == "Cancelled"
    assert slot_status(slot_id) == "Available"


def test_late_cancellation_needs_confirmation(data):
    appointment_id, _ = make_appointment(data, 2)
    client = client_for(data["patient"], "patient")

    assert post_cancel(client, appointment_id).status_code == 200
    assert status_of(appointment_id) == "Scheduled"
    post_cancel(client, appointment_id, confirmed="true")
    assert status_of(appointment_id) == "Cancelled"


def test_only_owner_or_receptionist_can_cancel(data):
    appointment_id, _ = make_appointment(data, 48)

    other = client_for(data["other_patient"], "patient")
    assert post_cancel(other, appointment_id).status_code == 403
    assert status_of(appointment_id) == "Scheduled"

    Appointment.cancel(appointment_id, data["other_doctor"], "receptionist")
    assert status_of(appointment_id) == "Cancelled"


def test_past_appointment_cannot_be_cancelled(data):
    appointment_id, slot_id = make_appointment(data, -48)

    with pytest.raises(InvalidStateError):
        Appointment.cancel(appointment_id, data["patient"], confirmed=True)

    assert status_of(appointment_id) == "Scheduled"
    assert slot_status(slot_id) == "Booked"


def test_history_keeps_versions(data):
    patient = data["patient"]

    assert MedicalHistory.add_version(patient, patient, "Asthma", "", "", "")
    assert MedicalHistory.add_version(patient, patient, "Asthma", "", "", "") is None
    assert MedicalHistory.add_version(patient, patient, "Asthma", "Dust", "", "")

    versions = MedicalHistory.list_versions(patient)
    assert [v.version_no for v in versions] == [2, 1]
    assert not versions[1].allergies


def test_only_the_patients_doctor_can_view_history(data):
    make_appointment(data, 48)
    url = f"/medical-history/patient/{data['patient']}"

    assert client_for(data["doctor"], "doctor").get(url).status_code == 200
    assert client_for(data["other_doctor"], "doctor").get(url).status_code == 403
    assert [p.user_id for p in MedicalHistory.list_patients(data["doctor"])] == [
        data["patient"]
    ]
def test_doctor_can_complete_past_appointment(data):
    appointment_id, _ = make_appointment(data, -2)

    result = Appointment.update_status(
        appointment_id,
        data["doctor"],
        "Completed",
    )

    assert result is True
    assert status_of(appointment_id) == "Completed"


def test_doctor_can_mark_past_appointment_no_show(data):
    appointment_id, _ = make_appointment(data, -2)

    result = Appointment.update_status(
        appointment_id,
        data["doctor"],
        "No-Show",
    )

    assert result is True
    assert status_of(appointment_id) == "No-Show"


def test_doctor_cannot_update_another_doctors_appointment(data):
    appointment_id, _ = make_appointment(data, -2)
    client = client_for(data["other_doctor"], "doctor")

    response = client.post(
        f"/appointments/{appointment_id}/status",
        data={"csrf_token": "token", "status": "Completed"},
    )

    assert response.status_code == 403
    assert status_of(appointment_id) == "Scheduled"


def test_future_appointment_cannot_be_completed(data):
    appointment_id, _ = make_appointment(data, 2)

    with pytest.raises(InvalidStateError):
        Appointment.update_status(
            appointment_id,
            data["doctor"],
            "Completed",
        )

    assert status_of(appointment_id) == "Scheduled"


def test_completed_appointment_cannot_be_updated_again(data):
    appointment_id, _ = make_appointment(data, -2)

    Appointment.update_status(
        appointment_id,
        data["doctor"],
        "Completed",
    )

    with pytest.raises(InvalidStateError):
        Appointment.update_status(
            appointment_id,
            data["doctor"],
            "No-Show",
        )

    assert status_of(appointment_id) == "Completed"
