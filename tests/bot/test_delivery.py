import re
from datetime import timedelta

import pytest
from asgiref.sync import async_to_sync
from django.db import DatabaseError
from django.utils import timezone
from django.utils.translation import get_language

from bot import delivery
from bot.app import build_app
from bot.delivery import deliver
from bot.render import home_message
from homes.models import Match
from people.models import Person
from tests.bot.conftest import CHAT, add_match, add_person

pytestmark = pytest.mark.django_db


def run_delivery() -> None:
    async def run() -> None:
        app = build_app("1:test")
        await app.initialize()
        await deliver(app.bot)
        await app.shutdown()

    async_to_sync(run)()


def test_sends_once_and_sets_sent_at(telegram, person, add_home):
    add_match(person, add_home())
    run_delivery()
    run_delivery()
    assert len(telegram.sent()) == 1
    assert "Voorbeeldstraat 1" in telegram.sent()[0]["text"]
    assert Match.objects.get().sent_at


@pytest.mark.parametrize(("homes", "messages"), [(5, 5), (6, 1)])
def test_five_homes_are_five_messages_six_are_one_list(telegram, person, add_home, homes, messages):
    for _ in range(homes):
        add_match(person, add_home())
    run_delivery()
    assert len(telegram.sent()) == messages
    assert not Match.objects.filter(sent_at=None).exists()


def test_message_is_in_the_language_of_the_person(telegram, add_home):
    add_match(add_person(language="nl"), add_home())
    run_delivery()
    assert "kale huur" in telegram.sent()[0]["text"]


def test_blocked_person_is_deactivated_and_others_still_get_homes(telegram, add_home):
    blocked, other = add_person(1), add_person(2)
    home = add_home()
    add_match(blocked, home)
    add_match(other, home)
    telegram.failures[1] = (403, {"description": "Forbidden: bot was blocked by the user"})
    run_delivery()
    blocked.refresh_from_db()
    assert not blocked.active
    assert len(telegram.sent(2)) == 1


def test_network_error_keeps_match_for_next_minute(telegram, person, add_home):
    add_match(person, add_home())
    telegram.failures[CHAT] = (502, {"description": "Bad Gateway"})
    run_delivery()
    assert Match.objects.get().sent_at is None
    telegram.failures.clear()
    run_delivery()
    assert Match.objects.get().sent_at


def test_one_refused_message_does_not_stop_the_next(telegram, person, add_home, monkeypatch):
    add_match(person, add_home())
    add_match(person, add_home())
    original = telegram.do_request

    async def refuse_first(request, url, method, request_data=None, **options):
        if request_data and "Voorbeeldstraat 1" in str(request_data.parameters.get("text")):
            return 400, b'{"ok": false, "description": "Bad Request: broken"}'
        return await original(request, url, method, request_data, **options)

    monkeypatch.setattr(telegram, "do_request", refuse_first)
    run_delivery()
    assert "Voorbeeldstraat 2" in telegram.sent()[0]["text"]


def test_telegram_asking_to_wait_stops_the_round(telegram, add_home):
    home = add_home()
    add_match(add_person(1), home)
    add_match(add_person(2), home)
    telegram.failures[1] = (429, {"description": "Too Many", "parameters": {"retry_after": 1}})
    run_delivery()
    assert not telegram.sent(2)


def test_paused_person_and_offline_home_are_not_sent(telegram, person, add_home):
    add_match(add_person(2, active=False), add_home())
    add_match(person, add_home(online=False))
    add_match(person, add_home(closes_at=timezone.now() - timedelta(minutes=1)))
    add_match(person, add_home(), fits=False)
    run_delivery()
    assert not telegram.sent() and not telegram.sent(2)


def test_message_shows_a_large_picture_above_the_text(telegram, person, add_home):
    add_match(person, add_home(photo_url="https://example.com/home.jpg"))
    run_delivery()
    assert telegram.sent()[0]["link_preview_options"] == {
        "url": "https://example.com/home.jpg",
        "prefer_large_media": True,
        "show_above_text": True,
    }


def test_home_without_a_picture_and_lists_show_no_preview(telegram, add_home):
    add_match(add_person(1), add_home())
    many = add_person(2)
    for _ in range(6):
        add_match(many, add_home(photo_url="https://example.com/home.jpg"))
    run_delivery()
    for chat_id in (1, 2):
        assert telegram.sent(chat_id)[0]["link_preview_options"] == {"is_disabled": True}


def refuse(telegram, monkeypatch, is_bad) -> None:
    original = telegram.do_request

    async def do_request(request, url, method, request_data=None, **options):
        if request_data and is_bad(request_data.parameters):
            return 400, b'{"ok": false, "description": "Bad Request: broken"}'
        return await original(request, url, method, request_data, **options)

    monkeypatch.setattr(telegram, "do_request", do_request)


def test_refused_picture_is_left_out(telegram, person, add_home, monkeypatch):
    add_match(person, add_home(photo_url="https://example.com/broken.jpg"))
    refuse(telegram, monkeypatch, lambda sent: "broken.jpg" in str(sent.get("link_preview_options")))
    run_delivery()
    assert telegram.sent()[0]["link_preview_options"] == {"is_disabled": True}
    assert Match.objects.get().sent_at


def test_one_bad_home_does_not_block_its_list(telegram, person, add_home, monkeypatch):
    for _ in range(6):
        add_match(person, add_home())
    refuse(telegram, monkeypatch, lambda sent: re.search(r"straat 1\b", sent.get("text", "")))
    run_delivery()
    assert len(telegram.sent()) == 5
    assert Match.objects.get(sent_at=None).home.address == "Voorbeeldstraat 1"


def test_person_who_pauses_during_the_round_gets_nothing_more(telegram, person, add_home, monkeypatch):
    late = add_person(2)
    for receiver in (person, person, late):
        add_match(receiver, add_home())
    original = telegram.do_request

    async def pause_after_first(request, url, method, request_data=None, **options):
        answer = await original(request, url, method, request_data, **options)
        if url.endswith("sendMessage"):
            await Person.objects.aupdate(active=False)
        return answer

    monkeypatch.setattr(telegram, "do_request", pause_after_first)
    run_delivery()
    assert len(telegram.sent()) == 1
    assert not telegram.sent(2)


def test_crash_for_one_person_does_not_stop_the_others(telegram, add_home, monkeypatch):
    home = add_home()
    add_match(add_person(1, language="en"), home)
    add_match(add_person(2, language="nl"), home)

    def crash_in_english(match):
        if get_language() == "en":
            raise DatabaseError("database is locked")
        return home_message(match)

    monkeypatch.setattr(delivery, "home_message", crash_in_english)
    run_delivery()
    assert len(telegram.sent(2)) == 1


def test_home_that_stops_fitting_during_the_round_is_not_sent(telegram, person, add_home, monkeypatch):
    for _ in range(3):
        add_match(person, add_home())
    original = telegram.do_request

    async def change_after_first(request, url, method, request_data=None, **options):
        answer = await original(request, url, method, request_data, **options)
        if url.endswith("sendMessage"):
            await Match.objects.aupdate(fits=False)
        return answer

    monkeypatch.setattr(telegram, "do_request", change_after_first)
    run_delivery()
    assert len(telegram.sent()) == 1
