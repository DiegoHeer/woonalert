from datetime import timedelta

import pytest
from django.utils import timezone

from tests.bot.conftest import add_match, add_person

pytestmark = pytest.mark.django_db


def test_applied_and_not_for_me_are_saved(phone, person, add_home):
    match = add_match(person, add_home())
    phone.tap(f"answer:{match.pk}:applied")
    assert phone.buttons[f"answer:{match.pk}:applied"].startswith("✅")
    phone.tap(f"answer:{match.pk}:not_for_me")
    match.refresh_from_db()
    assert match.answer == "not_for_me"


def test_answer_for_somebody_else_is_ignored(phone, person, add_home):
    match = add_match(add_person(2), add_home())
    phone.tap(f"answer:{match.pk}:applied")
    match.refresh_from_db()
    assert match.answer == ""


def test_today_shows_homes_sent_today_again(phone, person, add_home):
    assert "No homes" in phone.say("/today")
    add_match(person, add_home(), sent_at=timezone.now())
    add_match(person, add_home(), sent_at=timezone.now() - timedelta(days=2))
    text = phone.say("/today")
    assert "Voorbeeldstraat 1" in text and "Voorbeeldstraat 2" not in text
    assert phone.telegram.sent()[-1]["link_preview_options"] == {"is_disabled": True}


def test_answer_for_a_deleted_home_keeps_the_message(phone, person):
    phone.tap("answer:999:applied")
    assert not phone.telegram.sent()
    name, parameters = phone.telegram.calls[-1]
    assert name == "answerCallbackQuery"
    assert "gone" in parameters["text"]


def test_late_tap_still_counts(phone, person, add_home, telegram):
    match = add_match(person, add_home())
    telegram.refused["answerCallbackQuery"] = (400, {"description": "Bad Request: query is too old"})
    phone.tap(f"answer:{match.pk}:applied")
    match.refresh_from_db()
    assert match.answer == "applied"
