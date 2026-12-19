import copy
from types import SimpleNamespace

import pytest

from models import db
from models.errors import AppointmentAccessError
from models.prescription import AllergyWarning, Prescription, PrescriptionError

ITEMS = [
    {"drug_name": "Amlodipine", "dosage": "5 mg", "frequency": "Once daily", "duration": "30 days"},
    {"drug_name": "Aspirin", "dosage": "75 mg", "frequency": "Once daily", "duration": "30 days"},
]


class FakeCursor:
    def __init__(self, fail_on_item=None):
        self.calls = []
        self.item_inserts = 0
        self.fail_on_item = fail_on_item

    def execute(self, sql, params=()):
        self.calls.append((sql, params))
        if "INSERT INTO prescription_items" in sql:
            self.item_inserts += 1
            if self.item_inserts == self.fail_on_item:
                raise RuntimeError("item insert failed")

    def fetchone(self):
        return (77,)


class FakeConnection:
    def __init__(self, cursor):
        self.cursor_obj = cursor
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def cursor(self):
        return self.cursor_obj

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


@pytest.fixture
def items():
    return copy.deepcopy(ITEMS)


@pytest.fixture
def appointment(monkeypatch):
    row = SimpleNamespace(appointment_id=1, patient_id=5, status="Completed")
    monkeypatch.setattr(Prescription, "appointment_for_doctor", staticmethod(lambda aid, did: row))
    return row


def set_allergies(monkeypatch, text):
    history = SimpleNamespace(allergies=text) if text is not None else None
    monkeypatch.setattr("models.prescription.MedicalHistory.latest", staticmethod(lambda pid: history))


def use_connection(monkeypatch, fail_on_item=None):
    connection = FakeConnection(FakeCursor(fail_on_item))
    monkeypatch.setattr(db, "get_connection", lambda: connection)
    return connection


def test_has_allergy_matches_recorded_drug(monkeypatch):
    set_allergies(monkeypatch, "Penicillin, Aspirin")
    assert Prescription.has_allergy(5, "aspirin")
    assert Prescription.has_allergy(5, "Penicillin V")
    assert not Prescription.has_allergy(5, "Amlodipine")


def test_has_allergy_without_history_or_allergies(monkeypatch):
    set_allergies(monkeypatch, None)
    assert not Prescription.has_allergy(5, "Aspirin")
    set_allergies(monkeypatch, "")
    assert not Prescription.has_allergy(5, "Aspirin")


def test_issue_saves_prescription_and_all_items(monkeypatch, appointment, items):
    set_allergies(monkeypatch, "Penicillin")
    connection = use_connection(monkeypatch)
    assert Prescription.issue(1, 9, items, "Take after food") == 77
    assert connection.committed and not connection.rolled_back and connection.closed
    inserts = [c for c in connection.cursor_obj.calls if "INSERT INTO prescription_items" in c[0]]
    assert len(inserts) == 2


def test_allergy_without_confirmation_saves_nothing(monkeypatch, appointment, items):
    set_allergies(monkeypatch, "Aspirin")

    def forbidden():
        raise AssertionError("database must not be touched")

    monkeypatch.setattr(db, "get_connection", forbidden)
    with pytest.raises(AllergyWarning) as warning:
        Prescription.issue(1, 9, items, "", False)
    assert warning.value.drugs == ["Aspirin"]


def test_allergy_confirmation_is_added_to_notes(monkeypatch, appointment, items):
    set_allergies(monkeypatch, "Aspirin")
    connection = use_connection(monkeypatch)
    Prescription.issue(1, 9, items, "Review in two weeks", True)
    notes = connection.cursor_obj.calls[0][1][2]
    assert "Review in two weeks" in notes
    assert "Allergy warning confirmed for: Aspirin" in notes


def test_failure_on_second_item_rolls_everything_back(monkeypatch, appointment, items):
    set_allergies(monkeypatch, None)
    connection = use_connection(monkeypatch, fail_on_item=2)
    with pytest.raises(RuntimeError):
        Prescription.issue(1, 9, items, "")
    assert connection.rolled_back and not connection.committed and connection.closed


def test_empty_item_list_is_rejected(monkeypatch, appointment):
    with pytest.raises(PrescriptionError):
        Prescription.issue(1, 9, [], "")


def test_item_with_missing_field_is_rejected(monkeypatch, appointment, items):
    items[1]["duration"] = ""
    with pytest.raises(PrescriptionError):
        Prescription.issue(1, 9, items, "")


def test_cancelled_appointment_is_rejected(monkeypatch, items):
    row = SimpleNamespace(appointment_id=1, patient_id=5, status="Cancelled")
    monkeypatch.setattr(Prescription, "appointment_for_doctor", staticmethod(lambda aid, did: row))
    with pytest.raises(PrescriptionError):
        Prescription.issue(1, 9, items, "")


def test_other_doctors_appointment_is_forbidden(monkeypatch, items):
    def denied(aid, did):
        raise AppointmentAccessError()

    monkeypatch.setattr(Prescription, "appointment_for_doctor", staticmethod(denied))
    with pytest.raises(AppointmentAccessError):
        Prescription.issue(1, 9, items, "")


def test_can_view_only_for_owner_patient_and_issuing_doctor():
    header = SimpleNamespace(patient_id=5, doctor_id=9)
    assert Prescription.can_view(header, 5, "patient")
    assert Prescription.can_view(header, 9, "doctor")
    assert not Prescription.can_view(header, 6, "patient")
    assert not Prescription.can_view(header, 10, "doctor")
    assert not Prescription.can_view(header, 5, "receptionist")
