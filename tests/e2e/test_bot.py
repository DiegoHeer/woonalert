import pytest

from tests.e2e.conftest import App, Chat

pytestmark = pytest.mark.e2e


def test_invite_and_setup(app: App):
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
    assert "Klaar" in chat.say("1990")
    assert (
        app.shell("from people.models import Person; print(Person.objects.ready().get(chat_id=7001).income)") == "45000"
    )
