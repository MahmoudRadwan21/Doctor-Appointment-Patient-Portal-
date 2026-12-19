from datetime import date

import pytest

from controllers.auth.auth_controller import read_birth_date


def fields(day, month, year):
    return {"birth_day": day, "birth_month": month, "birth_year": year}


@pytest.mark.parametrize("day, month, year, expected", [
    ("5", "3", "1999", date(1999, 3, 5)),
    ("05", "03", "1999", date(1999, 3, 5)),
    ("29", "2", "2000", date(2000, 2, 29)),
])
def test_valid_dates(day, month, year, expected):
    assert read_birth_date(fields(day, month, year)) == expected


def test_arabic_indic_digits_are_accepted():
    form = fields("\u0665", "\u0663", "\u0661\u0669\u0669\u0669")
    assert read_birth_date(form) == date(1999, 3, 5)


@pytest.mark.parametrize("day, month, year", [
    ("30", "2", "2000"),
    ("31", "4", "2000"),
    ("29", "2", "2001"),
    ("0", "1", "2000"),
    ("1", "13", "2000"),
    ("1", "1", "99"),
    ("1", "1", "1899"),
    ("a", "1", "2000"),
    ("", "", ""),
    ("\u00b2", "1", "2000"),
    ("1", "1", "20000"),
    ("123", "1", "2000"),
])
def test_invalid_dates(day, month, year):
    assert read_birth_date(fields(day, month, year)) is None


def test_future_date_is_rejected():
    next_year = str(date.today().year + 1)
    assert read_birth_date(fields("1", "1", next_year)) is None


def test_old_single_field_is_still_accepted():
    assert read_birth_date({"date_of_birth": "1999-03-05"}) == date(1999, 3, 5)
