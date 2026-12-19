import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, time, timedelta

import pytest

from models import db
from models.appointment import Appointment
from models.errors import SlotUnavailableError
from models.slot import Slot

DAY = date.today() + timedelta(days=30)


def insert(sql, params):
    conn = db.get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(sql, params)
        new_id = cursor.fetchone()[0]
        conn.commit()
        return new_id
    finally:
        conn.close()


def new_user(role):
    return insert(
        "INSERT INTO users (full_name, email, password_hash, role) "
        "OUTPUT INSERTED.user_id VALUES (?, ?, 'x', ?)",
        ("Temp", f"{uuid.uuid4().hex}@test.local", role))


@pytest.fixture
def data():
    name = uuid.uuid4().hex
    specialty = insert(
        "INSERT INTO specialties (name_en, name_ar) "
        "OUTPUT INSERTED.specialty_id VALUES (?, ?)", (name, name))
    doctor = new_user("doctor")
    db.execute("INSERT INTO doctors (user_id, specialty_id) VALUES (?, ?)",
               (doctor, specialty))
    patient = new_user("patient")
    db.execute(
        "INSERT INTO patients (user_id, date_of_birth, gender, consent_at) "
        "VALUES (?, '2000-01-01', 'Male', SYSDATETIME())", (patient,))

    yield doctor, patient

    db.execute("DELETE FROM appointments WHERE patient_id = ?", (patient,))
    db.execute("DELETE FROM slots WHERE doctor_id = ?", (doctor,))
    db.execute("DELETE FROM patients WHERE user_id = ?", (patient,))
    db.execute("DELETE FROM doctors WHERE user_id = ?", (doctor,))
    db.execute("DELETE FROM users WHERE user_id IN (?, ?)", (doctor, patient))
    db.execute("DELETE FROM specialties WHERE specialty_id = ?", (specialty,))


def first_slot(doctor):
    Slot.generate(doctor, DAY, time(9), time(10))
    return Slot.find_available(doctor, DAY)[0].slot_id


def test_book_then_reject_second_booking(data):
    doctor, patient = data
    slot_id = first_slot(doctor)

    assert Appointment.book(patient, slot_id, "Online")
    assert Slot.find_available(doctor, DAY)[0].status == "Booked"
    with pytest.raises(SlotUnavailableError):
        Appointment.book(patient, slot_id, "Online")


def test_only_one_of_100_bookings_succeeds(data):
    doctor, patient = data
    slot_id = first_slot(doctor)

    def attempt(_):
        try:
            Appointment.book(patient, slot_id, "Online")
            return True
        except SlotUnavailableError:
            return False

    with ThreadPoolExecutor(max_workers=100) as pool:
        results = list(pool.map(attempt, range(100)))

    assert results.count(True) == 1
    rows = db.query(
        "SELECT 1 FROM appointments WHERE slot_id = ? AND status = 'Scheduled'",
        (slot_id,))
    assert len(rows) == 1


def test_generate_twice_skips_existing(data):
    doctor, _ = data

    assert Slot.generate(doctor, DAY, time(9), time(17)) == (16, 0)
    assert Slot.generate(doctor, DAY, time(9), time(17)) == (0, 16)


def test_block_and_release(data):
    doctor, patient = data
    slot_id = first_slot(doctor)

    assert Slot.block(slot_id, doctor)
    assert Slot.release(slot_id, doctor)
    Appointment.book(patient, slot_id, "Online")
    assert not Slot.block(slot_id, doctor)



def test_booking_with_wrong_doctor_is_rejected(data):
    doctor, patient = data
    slot_id = first_slot(doctor)
    with pytest.raises(SlotUnavailableError):
        Appointment.book(patient, slot_id, "Online", doctor_id=doctor + 1)
    assert Slot.find_available(doctor, DAY)[0].status == "Available"


def test_booking_with_matching_doctor_succeeds(data):
    doctor, patient = data
    slot_id = first_slot(doctor)
    assert Appointment.book(patient, slot_id, "Online", doctor_id=doctor)