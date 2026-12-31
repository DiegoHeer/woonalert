import time

import pytest

from tests.e2e.conftest import App, Chat, wait_until

pytestmark = pytest.mark.e2e


def test_invite_setup_and_one_alert_per_home(app: App):
    chat = Chat(7001)
    assert "privé" in chat.say("/start")
    link = app.shell("from people.models import Person; print(Person.objects.create(name='Test').invite())")
    assert "taal" in chat.say("/start " + link.split("=")[1])
    chat.tap("set:language:nl")
    chat.tap("towns:rijnmond")
    chat.tap("towns_done")
    chat.tap("set:max_rent:1264")
    chat.tap("set:min_bedrooms:0")
    chat.tap("set:people:1")
    chat.say("45.000")
    assert "plekken" in chat.say("1990")
    assert "Klaar" in chat.tap("places_done")

    app.manage("check_sites")
    assert wait_until(lambda: alerts(chat, "Mathenesserdijk 9") == 1, seconds=15)
    assert alerts(chat, "Rijnsingel 437") == 0
    assert "€ 1.015,22 kale huur" in "".join(chat.received())

    app.restart()
    time.sleep(6)  # three delivery rounds
    assert alerts(chat, "Mathenesserdijk 9") == 1


def alerts(chat: Chat, address: str) -> int:
    return sum(address in text for text in chat.received())
