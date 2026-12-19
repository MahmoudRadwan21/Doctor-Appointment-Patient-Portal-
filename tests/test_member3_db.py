import uuid
from datetime import date, timedelta

import pytest

from models import db
from models.admin import Admin, StaffError
from models.doctor import Doctor
from models.slot import Slot
from models.specialty import Specialty

SLOT_STATUSES = {"Available", "Booked", "Blocked"}


@pytest.fixture(scope="module")
def database():
    try:
        connection = db.get_connection()
    except Exception as exc:
        pytest.skip(f"database not available: {exc}")
    connection.close()


def specialty_id(name):
    for row in Specialty.list_all("en"):
        if row.name == name:
            return row.specialty_id
    pytest.skip(f"specialty {name} is missing, run deployment/seed.sql first")


def remove_user(user_id):
    db.execute("DELETE FROM doctors WHERE user_id = ?", (user_id,))
    db.execute("DELETE FROM users WHERE user_id = ?", (user_id,))


def new_email():
    return f"test_{uuid.uuid4().hex[:8]}@clinic.test"


def test_create_doctor_account_tc04(database):
    email = new_email()
    user_id, password = Admin.create_staff("Test Doctor", email, "doctor", specialty_id("Cardiology"), "bio")
    try:
        user = db.query(
            "SELECT role, must_change_password, password_hash FROM users WHERE user_id = ?",
            (user_id,),
        )[0]
        assert user.role == "doctor"
        assert user.must_change_password in (1, True)
        assert user.password_hash != password
        assert db.query("SELECT 1 AS ok FROM doctors WHERE user_id = ?", (user_id,))
    finally:
        remove_user(user_id)


def test_create_receptionist_account_has_no_doctor_row(database):
    user_id, _ = Admin.create_staff("Test Desk", new_email(), "receptionist")
    try:
        assert not db.query("SELECT 1 AS ok FROM doctors WHERE user_id = ?", (user_id,))
    finally:
        remove_user(user_id)


def test_duplicate_email_is_rejected(database):
    email = new_email()
    user_id, _ = Admin.create_staff("Test Desk", email, "receptionist")
    try:
        with pytest.raises(StaffError):
            Admin.create_staff("Other Name", email.upper(), "receptionist")
    finally:
        remove_user(user_id)


def test_invalid_role_is_rejected():
    with pytest.raises(StaffError):
        Admin.create_staff("Name", new_email(), "admin")


def test_doctor_without_specialty_is_rejected():
    with pytest.raises(StaffError):
        Admin.create_staff("Name", new_email(), "doctor")


def test_unlock_user_clears_lock(database):
    user_id, _ = Admin.create_staff("Test Desk", new_email(), "receptionist")
    try:
        db.execute(
            "UPDATE users SET failed_attempts = 7, locked_until = DATEADD(MINUTE, 5, SYSDATETIME()) WHERE user_id = ?",
            (user_id,),
        )
        assert user_id in [u.user_id for u in Admin.locked_users()]
        Admin.unlock_user(user_id)
        user = db.query("SELECT failed_attempts, locked_until FROM users WHERE user_id = ?", (user_id,))[0]
        assert user.failed_attempts == 0 and user.locked_until is None
    finally:
        remove_user(user_id)


def test_search_by_specialty_tc11(database):
    doctors = Doctor.search_by_specialty(specialty_id("Cardiology"))
    assert doctors
    assert all(d.name_en == "Cardiology" for d in doctors)
    assert all(d.avg_rating is None or 1 <= d.avg_rating <= 5 for d in doctors)


def test_specialty_without_doctors_returns_empty_list(database):
    name = uuid.uuid4().hex[:10]
    db.execute("INSERT INTO specialties (name_en, name_ar) VALUES (?, ?)", (name, name))
    try:
        new_id = db.query("SELECT specialty_id FROM specialties WHERE name_en = ?", (name,))[0].specialty_id
        assert Doctor.search_by_specialty(new_id) == []
        assert Specialty.exists(new_id)
    finally:
        db.execute("DELETE FROM specialties WHERE name_en = ?", (name,))


def test_unknown_specialty_does_not_exist(database):
    assert not Specialty.exists(0)


def test_doctor_profile_and_slots_tc12(database):
    doctors = Doctor.search_by_specialty(specialty_id("Cardiology"))
    doctor = Doctor.find_by_id(doctors[0].doctor_id)
    assert doctor is not None and doctor.full_name
    slots = Slot.find_available(doctor.doctor_id, date.today() + timedelta(days=1))
    assert all(s.status in SLOT_STATUSES for s in slots)


def test_unknown_doctor_returns_none(database):
    assert Doctor.find_by_id(0) is None
