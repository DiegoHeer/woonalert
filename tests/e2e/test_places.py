import re
import time

import pytest

from tests.e2e.conftest import App, Browser, Chat, wait_until

pytestmark = pytest.mark.e2e

HOME = "Mathenesserdijk 9"  # 3.3 km from Coolsingel 40
JOINED = """
from people.models import Person
print(Person.objects.create(name='Places', chat_id={chat_id}, setup_done=True, municipalities=['Rotterdam'],
                            people=1, income=45000, birth_year=1990, max_rent=1264).pk)
"""


def joined(app: App, chat_id: int) -> tuple[Chat, str]:
    return Chat(chat_id), app.shell(JOINED.format(chat_id=chat_id))


def add_work(chat: Chat) -> None:
    chat.tap("places")
    chat.tap("place_new:work")
    chat.say("coolsingel 40 rotterdam")
    address = next(data for data, words in chat.buttons().items() if words == "Coolsingel 40, 3011AD Rotterdam")
    assert "💼 Work: Coolsingel 40" in chat.tap(address)


def alert(chat: Chat) -> str:
    def found() -> list[str]:
        return [text for text in chat.received() if HOME in text]

    assert wait_until(lambda: bool(found()), seconds=15)
    return found()[0]


def test_typed_address_gives_the_distance_in_the_alert(app: App):
    chat, _person = joined(app, 7101)
    add_work(chat)
    app.manage("check_sites")
    assert "💼 Work 3.3 km" in alert(chat)


def test_new_person_adds_a_school_with_a_location_during_the_setup(app: App):
    link = app.shell("from people.models import Person; print(Person.objects.create(name='New').invite())")
    chat = Chat(7102)
    chat.say("/start " + link.split("=")[1])
    for tap in ("set:language:nl", "town:Rotterdam", "towns_done", "set:max_rent:1264", "set:min_bedrooms:0"):
        chat.tap(tap)
    chat.tap("set:people:1")
    chat.say("45.000")
    assert "plekken" in chat.say("1990")
    chat.tap("place_new:school")
    assert "🎒 School: Locatie" in chat.send_location(51.92272076, 4.47920127)
    assert "Klaar" in chat.tap("places_done")
    app.manage("check_sites")
    assert "🎒 School 3,3 km" in alert(chat)


def test_search_problems_do_not_stop_the_chat(app: App):
    chat, _person = joined(app, 7103)
    chat.tap("place_new:work")
    assert "did not find" in chat.say("niets")
    assert "cannot search" in chat.say("storing")
    assert "💼 Work: Location" in chat.send_location(51.92272076, 4.47920127)


def test_a_slow_search_does_not_keep_others_waiting(app: App):
    (slow, _), (quick, _) = joined(app, 7107), joined(app, 7108)
    slow.tap("place_new:work")
    slow.say_without_waiting("traag")
    assert "/settings" in quick.say("/help")
    assert "Which one is right?" not in slow.received()
    assert wait_until(lambda: "Which one is right?" in slow.received(), seconds=15)


def test_many_quick_taps_save_one_place(app: App):
    chat, person = joined(app, 7109)
    for _ in range(6):
        chat.tap_without_waiting("place_pick:work:adr-2b8ff43ab15e2797010d826e22b3ff80")
    assert wait_until(lambda: len(chat.replies()) == 6, seconds=15)
    assert app.shell(f"from people.models import Place; print(Place.objects.filter(person_id={person}).count())") == "1"


def test_admin_sees_the_places_and_they_survive_a_restart(app: App):
    chat, person = joined(app, 7104)
    add_work(chat)
    app.restart()
    browser = Browser()
    browser.sign_in("admin@example.com")
    page = browser.get(f"/people/{person}/").text
    assert "Work: Coolsingel 40, 3011AD Rotterdam" in page


def test_admin_sees_the_distance_and_deletes_a_place(app: App):
    chat, person = joined(app, 7112)
    add_work(chat)
    app.manage("check_sites")
    alert(chat)
    browser = Browser()
    browser.sign_in("admin@example.com")
    assert "💼 Work 3.3 km" in browser.get(f"/homes/?person={person}").text
    delete = re.search(rf'href="(/people/{person}/places/\d+/delete/)"', browser.get(f"/people/{person}/").text)[1]
    assert "The place is deleted." in browser.submit(delete).text
    assert wait_until(
        lambda: any("Place removed: 💼 Work: Coolsingel 40" in text for text in chat.received()), seconds=15
    )
    assert "💼 Work" not in browser.get(f"/homes/?person={person}").text


def test_erase_removes_the_places(app: App):
    chat, person = joined(app, 7105)
    add_work(chat)
    count = f"from people.models import Place; print(Place.objects.filter(person_id={person}).count())"
    assert app.shell(count) == "1"
    chat.tap("delete:yes")
    assert app.shell(count) == "0"


def test_a_typed_address_is_not_in_the_logs(app: App):
    chat, _person = joined(app, 7106)
    chat.tap("place_new:work")
    chat.say("Geheimstraat 1")
    chat.say("storing Geheimstraat 1")
    logs = app.logs()
    assert "The address search failed: HTTPStatusError" in logs
    assert "Geheimstraat" not in logs


def test_a_limit_hides_a_home_and_removing_it_sends_the_home(app: App):
    chat, person = joined(app, 7110)
    unfinished = "update(setup_done=False, asking='places')"
    app.shell(f"from people.models import Person; Person.objects.filter(pk={person}).{unfinished}")
    add_work(chat)
    limit = next(data for data in chat.buttons() if data.startswith("place_far:")).replace("place_far", "place_limit")
    chat.tap(f"{limit}:1")
    assert "Done" in chat.tap("places_done")
    app.manage("check_sites")
    time.sleep(6)  # three delivery rounds
    assert not any(HOME in text for text in chat.received())

    app.restart()
    browser = Browser()
    browser.sign_in("admin@example.com")
    assert "Homes further than 1 km are hidden." in browser.get(f"/people/{person}/").text
    page = browser.get(f"/homes/?person={person}&q=mathenesserdijk").text
    assert "Work is 3.4 km away. The limit is 1 km." in page

    chat.tap(f"{limit}:")
    assert "💼 Work 3.3 km" in alert(chat)


def test_unknown_distance_is_sent_with_a_warning(app: App):
    chat, person = joined(app, 7111)
    app.shell(
        f"from people.models import Place; Place.objects.create(person_id={person}, kind='work', "
        "latitude=51.92, longitude=4.48, limit=1)"
    )
    app.shell(
        "from homes.models import Home; Home.objects.create(site='test', external_id='1', address='Nergens 1', "
        "place='Rotterdam', municipality='Rotterdam', rent=500, bedrooms=2, allocation='lottery', "
        "url='https://example.com')"
    )
    chat.tap("set:people:1")  # the homes are judged again
    assert wait_until(lambda: any("Nergens 1" in text for text in chat.received()), seconds=15)
    message = next(text for text in chat.received() if "Nergens 1" in text)
    assert "📍 Distance unknown" in message
    assert "⚠️ I do not know how far" in message
