import pytest

from homes.models import Match
from people.models import Person, Place
from tests.bot.conftest import add_person, add_place
from tests.conftest import COOLSINGEL, addresses_answer

pytestmark = pytest.mark.django_db

ID = COOLSINGEL["id"]
SCHOOL = (51.91374023, 4.43329391)


def test_add_work_by_typing(phone, person, addresses):
    assert "address or postcode" in phone.tap("place_new:work")
    assert "right" in phone.say("coolsingel 40 rotterdam")
    assert phone.buttons[f"place_pick:work:{ID}"] == "Coolsingel 40, 3011AD Rotterdam"
    assert "Coolsingel 40, 3011AD Rotterdam" in phone.tap(f"place_pick:work:{ID}")
    place = person.places.get()
    assert (place.kind, place.address, place.point) == (
        "work",
        "Coolsingel 40, 3011AD Rotterdam",
        (51.92272076, 4.47920127),
    )


@pytest.mark.parametrize("kind", Place.Kind.values)
def test_every_button_fits_in_64_bytes(phone, person, addresses, kind):
    phone.tap(f"place_new:{kind}")
    phone.say("coolsingel 40")
    assert f"place_pick:{kind}:{ID}" in phone.buttons
    assert all(len(data.encode()) <= 64 for data in phone.buttons)


def test_add_school_with_a_location(phone, person):
    phone.tap("place_new:school")
    assert "Location" in phone.send_location(*SCHOOL)
    place = person.places.get()
    assert (place.kind, place.address, place.point) == ("school", "", SCHOOL)


def test_a_place_from_the_telegram_search_keeps_its_name(phone, person):
    phone.tap("place_new:other")
    assert "A &amp; B &lt;x&gt;" in phone.send_location(*SCHOOL, title="A & B <x>")
    assert person.places.get().address == "A & B <x>"


def test_a_very_long_name_is_cut(phone, person):
    phone.tap("place_new:other")
    phone.send_location(*SCHOOL, title="x" * 300)
    assert len(person.places.get().address) == 200


def test_double_tap_saves_one_place(phone, person, addresses):
    phone.tap(f"place_pick:work:{ID}")
    phone.tap(f"place_pick:work:{ID}")
    assert person.places.count() == 1


def test_no_more_than_five_places(phone, person, addresses):
    for _ in range(5):
        add_place(person, "school", latitude=52.0)
    assert "5 places" in phone.tap(f"place_pick:work:{ID}")
    Person.objects.update(asking="place:work")
    assert "5 places" in phone.send_location(*SCHOOL)
    assert person.places.count() == 5
    phone.tap("places")
    assert not any(data.startswith("place_new") for data in phone.buttons)


def test_location_without_a_question_saves_nothing(phone, person):
    assert "/settings" in phone.send_location(*SCHOOL)
    assert not Place.objects.exists()


def test_live_location_updates_save_nothing(phone, person):
    phone.tap("place_new:work")
    phone.send_location(*SCHOOL)
    phone.tap("place_new:work")
    phone.move_live_location(51.95, 4.45)
    assert person.places.count() == 1


def test_location_from_a_stranger_gets_the_private_answer(phone, db):
    assert "private" in phone.send_location(*SCHOOL)


def test_remove_a_place(phone, person):
    place, other = add_place(person), add_place(person, "school")
    phone.tap("places")
    assert phone.buttons[f"place:{place.pk}"] == "💼 Work: Coolsingel 40, 3011AD Rotterdam"
    phone.tap(f"place:{place.pk}")
    phone.tap(f"place_remove:{place.pk}")
    assert person.places.get() == other
    assert f"place:{place.pk}" not in phone.buttons


def test_place_of_another_person_cannot_be_seen_or_removed(phone, person):
    place = add_place(add_person(2002), address="Geheimstraat 1")
    assert "Geheimstraat" not in phone.tap(f"place:{place.pk}")
    phone.tap(f"place_remove:{place.pk}")
    assert Place.objects.get() == place


def test_address_that_is_not_found_can_be_typed_again(phone, person, addresses):
    phone.tap("place_new:work")
    addresses.payload = addresses_answer()
    assert "did not find" in phone.say("xqzzv")
    addresses.payload = addresses_answer(COOLSINGEL)
    assert "right" in phone.say("coolsingel 40")


@pytest.mark.parametrize("answer", ["typed", "tapped"])
def test_search_that_fails_asks_for_a_location(phone, person, addresses, answer):
    phone.tap("place_new:work")
    addresses.status = 500
    text = phone.say("coolsingel 40") if answer == "typed" else phone.tap(f"place_pick:work:{ID}")
    assert "cannot search" in text
    person.refresh_from_db()
    assert person.asking == "place:work"


def test_skip_in_the_setup_is_one_tap(phone, add_home):
    add_home()
    person = add_person(setup_done=False, asking="birth_year")
    assert "important" in phone.say("1990")
    assert phone.buttons["places_done"] == "Skip"
    assert person not in Person.objects.ready()
    assert "Done" in phone.tap("places_done")
    assert person in Person.objects.ready()
    assert Match.objects.get().fits


def test_place_in_the_setup_then_done(phone, addresses):
    person = add_person(setup_done=False, asking="places")
    phone.tap("place_new:work")
    phone.tap(f"place_pick:work:{ID}")
    phone.tap("places")
    assert phone.buttons["places_done"] == "Done"
    assert "a home fits you" in phone.tap("places_done")
    assert person.places.count() == 1


@pytest.mark.parametrize(("asking", "text"), [("places", "important"), ("place:work", "address or postcode")])
def test_start_during_the_places_question_asks_it_again(phone, asking, text):
    add_person(setup_done=False, asking=asking)
    assert text in phone.say("/start")
    assert text in phone.tap("ask:income")


def test_text_at_the_list_of_places_shows_the_list_again(phone, addresses):
    add_person(setup_done=False, asking="places")
    assert "important" in phone.say("coolsingel 40")
    assert not addresses.asked


def test_old_done_button_does_not_end_an_unfinished_setup(phone):
    person = add_person(setup_done=False, asking="municipalities", municipalities=[])
    assert "municipalities" in phone.tap("places_done")
    assert person not in Person.objects.ready()


def test_settings_show_the_number_of_places(phone, person):
    add_place(person)
    phone.say("/settings")
    assert phone.buttons["places"] == "Important places: 1"
    phone.tap("places")
    assert "your settings" in phone.tap("places_done")


def test_delete_erases_the_places(phone, person):
    add_place(person)
    phone.tap("delete:yes")
    assert not Place.objects.exists()


def test_another_question_replaces_the_address_question(phone, person, addresses):
    phone.tap("place_new:work")
    phone.tap("ask:income")
    phone.say("46700")
    person.refresh_from_db()
    assert person.income == 46_700
    assert not addresses.asked


def test_text_after_the_place_is_saved_is_no_address(phone, person, addresses):
    phone.tap("place_new:work")
    phone.send_location(*SCHOOL)
    assert "/settings" in phone.say("thanks")
    assert not addresses.asked


def test_wrong_kind_shows_the_list(phone, person):
    assert "important" in phone.tap("place_new:moon")


def test_no_add_button_when_five_places_are_saved(phone, person):
    places = [add_place(person, "school") for _ in range(5)]
    phone.tap(f"place:{places[0].pk}")
    assert "places" not in phone.buttons
    phone.tap(f"place_remove:{places[1].pk}")
    phone.tap(f"place:{places[0].pk}")
    assert "places" in phone.buttons


def test_setup_without_a_town_does_not_end(phone):
    person = add_person(setup_done=False, asking="places", municipalities=[])
    assert "at least one town" in phone.tap("places_done")
    assert not Person.objects.get(pk=person.pk).setup_done


def test_location_before_the_kind_says_to_tap_a_kind(phone):
    person = add_person(setup_done=False, asking="places")
    assert "First tap what it is" in phone.send_location(*SCHOOL)
    assert "place_new:work" in phone.buttons
    assert not person.places.exists()
