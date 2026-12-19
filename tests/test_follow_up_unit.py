
from datetime import date, timedelta

import pytest

from models.follow_up import FollowUp


@pytest.mark.parametrize(
    "instructions",
    ["", "   ", "x" * 1001],
)
def test_schedule_rejects_invalid_instructions(instructions):
    with pytest.raises(ValueError):
        FollowUp.schedule(
            1, 1, date.today(), instructions
        )


def test_schedule_rejects_past_date():
    yesterday = date.today() - timedelta(days=1)

    with pytest.raises(ValueError):
        FollowUp.schedule(1, 1, yesterday, "Take medication")


@pytest.mark.parametrize(
    "symptoms",
    ["", "   ", "x" * 2001],
)
def test_submit_report_rejects_invalid_symptoms(symptoms):
    with pytest.raises(ValueError):
        FollowUp.submit_report(1, 1, symptoms)


@pytest.mark.parametrize(
    "response",
    ["", "   ", "x" * 2001],
)
def test_respond_rejects_invalid_response(response):
    with pytest.raises(ValueError):
        FollowUp.respond(1, 1, response)
