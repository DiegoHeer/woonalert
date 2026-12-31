from decimal import Decimal

import pytest
from django.db import connection

from homes.models import Match
from people.models import Person
from sites.registry import READERS
from tests.bot.conftest import CHAT, add_person

pytestmark = pytest.mark.django_db


@pytest.fixture
def newcomer(phone) -> Person:
    person = Person.objects.create(name="Test")
    phone.say("/start " + person.invite().split("=")[1])
    return person


def test_setup_in_dutch_saves_all_preferences(phone, newcomer, add_home):
    add_home()
    assert "gemeenten" in phone.tap("set:language:nl")
    phone.tap("towns:haaglanden")
    phone.tap("town:Rotterdam")
    phone.tap("town:Delft")
    assert "huur" in phone.tap("towns_done")
    phone.tap("set:max_rent:960")
    phone.tap("set:min_bedrooms:1")
    phone.tap("set:people:2")
    phone.tap("set:children:1")
    phone.say("46.700")
    assert "plekken" in phone.say("1990")
    assert "Klaar" in phone.tap("places_done")
    assert "beheerder" in phone.text
    newcomer.refresh_from_db()
    towns = {*READERS["haaglanden"].municipalities, "Rotterdam"} - {"Delft"}
    assert set(newcomer.municipalities) == towns
    assert (newcomer.language, newcomer.max_rent, newcomer.min_bedrooms) == ("nl", Decimal(960), 1)
    assert (newcomer.people, newcomer.children, newcomer.income, newcomer.birth_year) == (2, 1, 46_700, 1990)
    assert newcomer.setup_done
    assert Match.objects.get().person == newcomer


def test_no_homes_before_the_setup_is_done(phone, newcomer, add_home):
    add_home()
    phone.tap("town:Rotterdam")
    phone.tap("towns_done")
    assert newcomer not in Person.objects.ready()
    assert not Match.objects.exists()


def test_all_towns_of_a_site_can_be_removed_again(phone, newcomer):
    phone.tap("towns:rijnmond")
    phone.tap("towns:rijnmond")
    newcomer.refresh_from_db()
    assert newcomer.municipalities == []


def test_at_least_one_town_is_needed(phone, newcomer):
    phone.tap("set:language:en")
    assert "at least one" in phone.tap("towns_done")


def test_one_person_is_not_asked_about_children(phone, newcomer):
    assert "income" in phone.tap("set:people:1")


def test_fewer_people_lowers_the_children(phone):
    person = add_person(people=4, children=3)
    phone.tap("set:people:2")
    person.refresh_from_db()
    assert person.children == 1


@pytest.mark.parametrize("text", ["46.700", "46700", "€ 46.700", "46,700", "€ 46.700,00", "46 700", "46.700,-"])
def test_income_accepts_dutch_and_plain_numbers(phone, person, text):
    phone.tap("ask:income")
    phone.say(text)
    person.refresh_from_db()
    assert person.income == 46_700


@pytest.mark.parametrize("text", ["veel", "3.600", "-46700", "46.70.0", "99999999"])
def test_unclear_or_monthly_income_asks_again(phone, person, text):
    phone.tap("ask:income")
    assert "year" in phone.say(text)
    person.refresh_from_db()
    assert (person.income, person.asking) == (45_000, "income")


@pytest.mark.parametrize("field", ["income", "birth_year", "max_rent"])
def test_some_questions_can_be_skipped(phone, person, field):
    phone.tap(f"ask:{field}")
    phone.tap(f"set:{field}:")
    person.refresh_from_db()
    assert getattr(person, field) is None


@pytest.mark.parametrize("data", ["set:people:", "set:people:0", "set:people:x", "set:name:x", "town:Parijs", "what"])
def test_old_or_wrong_buttons_change_nothing(phone, person, data):
    before = Person.objects.values().get()
    phone.tap(data)
    assert Person.objects.values("people", "municipalities", "name").get() == {
        name: before[name] for name in ("people", "municipalities", "name")
    }


def test_one_setting_can_change_alone_and_homes_are_judged_again(phone, person, add_home):
    add_home(rent=Decimal(1200))
    phone.tap("ask:max_rent")
    assert "settings" in phone.tap("set:max_rent:960")
    assert not Match.objects.get().fits
    phone.tap("set:max_rent:1264")
    assert Match.objects.get().fits


def test_reminder_can_be_switched_off(phone, person):
    phone.tap("set:directkans_reminder:0")
    person.refresh_from_db()
    assert person.directkans_reminder is False


def test_settings_show_the_current_values(phone):
    add_person(language="nl", max_rent=960, people=2)
    phone.say("/settings")
    assert phone.buttons["ask:max_rent"].endswith("€ 960")
    assert phone.buttons["ask:people"].endswith("2")
    assert phone.buttons["ask:municipalities"].endswith("1")
    assert phone.chat_id == CHAT


def test_changed_towns_count_without_done(phone, person, add_home):
    add_home(municipality="Schiedam")
    phone.tap("town:Schiedam")
    assert Match.objects.get().fits


def test_removing_the_last_town_warns_at_once(phone, person):
    assert "at least one" in phone.tap("town:Rotterdam")


def test_pause_during_setup_ends_when_the_setup_is_done(phone, newcomer):
    phone.tap("town:Rotterdam")
    phone.say("/pause")
    phone.tap("ask:income")
    phone.tap("set:income:")
    phone.tap("set:birth_year:")
    phone.tap("places_done")
    assert newcomer in Person.objects.ready()


@pytest.mark.parametrize(("text", "rent"), [("959,71", 960), ("959.71", 960), ("€ 1.263,32", 1264), ("960,00", 960)])
def test_cents_of_the_highest_rent_are_rounded_up(phone, person, text, rent):
    phone.tap("ask:max_rent")
    phone.say(text)
    person.refresh_from_db()
    assert person.max_rent == rent


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    ("before", "tap"),
    [
        ({}, "set:max_rent:741"),
        ({"people": 3, "children": 2}, "set:people:1"),
        ({}, "town:Schiedam"),
        ({"active": False}, "resume"),
        ({"setup_done": False, "asking": "places"}, "places_done"),
    ],
)
def test_the_bot_cannot_send_homes_between_a_change_and_its_judging(phone, monkeypatch, before, tap):
    steps = []
    save = Person.save

    def saving(person, **options) -> None:
        steps.append(("save", connection.in_atomic_block))
        save(person, **options)

    monkeypatch.setattr("homes.checking._judge", lambda *_args: steps.append(("judge", connection.in_atomic_block)))
    add_person(**before)
    monkeypatch.setattr(Person, "save", saving)
    phone.tap(tap)
    judged = steps.index(("judge", True))
    assert steps[judged - 1] == ("save", True)
