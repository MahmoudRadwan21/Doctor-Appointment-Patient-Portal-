from types import SimpleNamespace

import pytest

from models import db
from models.errors import AppointmentAccessError
from models.rating import Rating, RatingError


@pytest.fixture
def saved(monkeypatch):
    writes = []
    monkeypatch.setattr(db, "execute", lambda sql, params=(): writes.append(params))
    monkeypatch.setattr(db, "query", lambda sql, params=(): [])
    monkeypatch.setattr(
        Rating,
        "appointment_for_patient",
        staticmethod(lambda aid, pid: SimpleNamespace(status="Completed")),
    )
    return writes


def test_valid_score_is_saved(saved):
    Rating.submit(10, 5, 5, "Great doctor")
    assert saved == [(10, 5, "Great doctor")]


@pytest.mark.parametrize("score", [0, 6, -1, "abc", None])
def test_invalid_scores_are_rejected(saved, score):
    with pytest.raises(RatingError, match="rating_invalid_score"):
        Rating.submit(10, 5, score)
    assert saved == []


def test_second_rating_for_same_appointment_is_rejected(saved, monkeypatch):
    monkeypatch.setattr(db, "query", lambda sql, params=(): [SimpleNamespace(ok=1)])
    with pytest.raises(RatingError, match="rating_exists"):
        Rating.submit(10, 5, 4)
    assert saved == []


def test_only_completed_appointments_can_be_rated(saved, monkeypatch):
    monkeypatch.setattr(
        Rating,
        "appointment_for_patient",
        staticmethod(lambda aid, pid: SimpleNamespace(status="Scheduled")),
    )
    with pytest.raises(RatingError, match="rating_not_completed"):
        Rating.submit(10, 5, 4)
    assert saved == []


def test_other_patients_appointment_is_forbidden(saved, monkeypatch):
    def denied(aid, pid):
        raise AppointmentAccessError()

    monkeypatch.setattr(Rating, "appointment_for_patient", staticmethod(denied))
    with pytest.raises(AppointmentAccessError):
        Rating.submit(10, 5, 4)
    assert saved == []


def test_empty_comment_is_stored_as_null(saved):
    Rating.submit(10, 5, 3, "   ")
    assert saved == [(10, 3, None)]
