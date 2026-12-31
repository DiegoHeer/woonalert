import pytest
from django.core.exceptions import ImproperlyConfigured

from config.env import env
from homes.models import Match
from people.models import Person
from tests.bot.conftest import CHAT, Phone, add_person

pytestmark = pytest.mark.django_db


@pytest.fixture
def invited() -> Person:
    return Person.objects.create(name="Test")


def test_stranger_gets_private_reply_and_no_record(phone):
    for text in ("/start", "/start wrong", "/settings", "hello"):
        assert "private" in phone.say(text)
    assert "private" in phone.tap("ask:income")
    assert not Person.objects.exists()


def test_invite_link_has_a_new_token_every_time(invited, telegram):
    first, second = invited.invite(), invited.invite()
    assert first.startswith("https://t.me/test_bot?start=")
    assert first != second


def test_token_works_once(phone, telegram, invited):
    token = invited.invite().split("=")[1]
    assert "language" in phone.say(f"/start {token}")
    invited.refresh_from_db()
    assert (invited.chat_id, invited.invite_token) == (CHAT, None)
    assert "private" in Phone(telegram, chat_id=2002).say(f"/start {token}")


def test_joined_person_keeps_their_chat_when_they_open_another_invite(phone, person, invited):
    token = invited.invite().split("=")[1]
    assert "settings" in phone.say(f"/start {token}")
    invited.refresh_from_db()
    assert invited.chat_id is None


def test_joined_person_starting_again_sees_settings(phone, person):
    assert "settings" in phone.say("/start")
    assert "ask:income" in phone.buttons


def test_pause_stops_and_resumes(phone, person, add_home):
    add_home()
    phone.say("/pause")
    person.refresh_from_db()
    assert not person.active
    phone.tap("resume")
    person.refresh_from_db()
    assert person.active
    assert Match.objects.get().fits


def test_starting_again_wakes_a_person_who_blocked_the_bot(phone):
    person = add_person(active=False)
    phone.say("/start")
    person.refresh_from_db()
    assert person.active


def test_delete_needs_confirm_and_erases_person_and_matches(phone, person, add_home):
    Match.objects.create(person=person, home=add_home(), fits=True)
    phone.say("/delete")
    assert Person.objects.exists()
    phone.tap("delete:no")
    assert Person.objects.exists()
    phone.tap("delete:yes")
    assert not Person.objects.exists()
    assert not Match.objects.exists()


def test_help_lists_the_commands(phone, person):
    text = phone.say("/help")
    assert all(command in text for command in ("/settings", "/today", "/pause", "/delete"))


def test_unknown_text_gets_help(phone, person):
    assert "/settings" in phone.say("hello")


def test_new_invite_moves_a_person_to_another_chat(person, telegram):
    token = person.invite().split("=")[1]
    assert "settings" in Phone(telegram, chat_id=2002).say(f"/start {token}")
    person.refresh_from_db()
    assert person.chat_id == 2002


def test_invite_needs_the_name_of_the_bot(invited, telegram, monkeypatch):
    monkeypatch.setattr(env, "telegram_bot_name", "")
    with pytest.raises(ImproperlyConfigured, match="TELEGRAM_BOT_NAME"):
        invited.invite()
