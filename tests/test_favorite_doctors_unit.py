from types import SimpleNamespace
import pytest

from models import db
from models.favorite_doctor import FavoriteDoctor, FavoriteDoctorError


def test_add_favorite_inserts_new_record(monkeypatch):
    executed = []

    def fake_query(sql, params=()):
        if "FROM doctors" in sql:
            return [SimpleNamespace(doctor_id=10)]
        if "FROM favorite_doctors" in sql:
            return []
        return []

    def fake_execute(sql, params=()):
        executed.append((sql, params))

    monkeypatch.setattr(db, "query", fake_query)
    monkeypatch.setattr(db, "execute", fake_execute)

    added = FavoriteDoctor.add_favorite(patient_id=1, doctor_id=10)
    assert added is True
    assert len(executed) == 1
    assert "INSERT INTO favorite_doctors" in executed[0][0]
    assert executed[0][1] == (1, 10)


def test_add_favorite_duplicate_is_idempotent(monkeypatch):
    executed = []

    def fake_query(sql, params=()):
        if "FROM doctors" in sql:
            return [SimpleNamespace(doctor_id=10)]
        if "FROM favorite_doctors" in sql:
            return [SimpleNamespace(ok=1)]
        return []

    monkeypatch.setattr(db, "query", fake_query)
    monkeypatch.setattr(db, "execute", lambda sql, params=(): executed.append((sql, params)))

    added = FavoriteDoctor.add_favorite(patient_id=1, doctor_id=10)
    assert added is False
    assert executed == []


def test_add_favorite_missing_doctor_raises_lookup_error(monkeypatch):
    monkeypatch.setattr(db, "query", lambda sql, params=(): [])
    with pytest.raises(LookupError):
        FavoriteDoctor.add_favorite(patient_id=1, doctor_id=999)


def test_add_favorite_invalid_id_raises_error():
    with pytest.raises(FavoriteDoctorError):
        FavoriteDoctor.add_favorite(patient_id=1, doctor_id="abc")


def test_remove_favorite_executes_delete(monkeypatch):
    executed = []
    monkeypatch.setattr(db, "execute", lambda sql, params=(): executed.append((sql, params)))

    FavoriteDoctor.remove_favorite(patient_id=1, doctor_id=10)
    assert len(executed) == 1
    assert "DELETE FROM favorite_doctors" in executed[0][0]
    assert executed[0][1] == (1, 10)


def test_list_favorites_returns_patient_doctors(monkeypatch):
    expected = [
        SimpleNamespace(doctor_id=10, doctor_name="Dr. Sara", specialty_name="Cardiology"),
    ]
    monkeypatch.setattr(db, "query", lambda sql, params=(): expected)

    rows = FavoriteDoctor.list_favorites(patient_id=1)
    assert rows == expected