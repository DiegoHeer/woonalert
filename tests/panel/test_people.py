import re
from datetime import timedelta

import pytest
from django.utils import timezone

from homes.models import Match
from panel import people
from panel.words import looks_for, state
from people.models import Person
from tests.bot.conftest import CHAT, add_match, add_person, add_place
from tests.panel.conftest import text_of

pytestmark = pytest.mark.django_db


@pytest.fixture
def save(panel):
    """Open the page of a person, change some fields and save, as the admin does."""

    def submit(person: Person, meanwhile=lambda: None, **changes) -> str:
        data = filled_in(panel, f"/people/{person.pk}/") | changes
        meanwhile()
        answer = panel.post(f"/people/{person.pk}/", {name: value for name, value in data.items() if value is not None})
        assert answer.status_code == 302, answer.context["form"].errors
        return text_of(panel.get(answer.url))

    return submit


def filled_in(panel, page: str) -> dict:
    form = panel.get(page).context["form"]
    shown = {name: form[name].value() for name in form.fields}
    data = shown | {form[name].html_initial_name: value for name, value in shown.items()}
    return {name: value for name, value in data.items() if value is not None and value is not False}


@pytest.mark.parametrize(
    ("changes", "words"),
    [
        ({}, "Gets homes"),
        ({"chat_id": None}, "Not joined yet"),
        ({"setup_done": False}, "Setup not finished"),
        ({"active": False}, "Paused"),
        ({"municipalities": []}, "No towns chosen"),
    ],
)
def test_five_states(panel, changes, words):
    person = add_person(**{"chat_id": 5} | changes)
    assert state(person)[1] == words
    assert words in text_of(panel.get("/people/")) and words in text_of(panel.get(f"/people/{person.pk}/"))


@pytest.mark.parametrize(
    ("changes", "sentence"),
    [
        ({}, "Rotterdam. No highest rent, a studio is OK, for 1 person."),
        (
            {"municipalities": ["Delft", "Schiedam"], "max_rent": 900, "min_bedrooms": 1, "people": 2, "children": 1},
            "Delft and Schiedam. Up to €900 a month, 1 bedroom or more, for 2 people, 1 of them a child.",
        ),
        (
            {"municipalities": list("ABCDE"), "min_bedrooms": 2, "people": 4, "children": 2},
            "A, B, C and 2 more towns. No highest rent, 2 bedrooms or more, for 4 people, 2 of them children.",
        ),
        ({"municipalities": []}, "Test gets nothing without a town."),
        ({"municipalities": [], "setup_done": False}, "Test did not answer all questions yet."),
        ({"municipalities": [], "chat_id": None}, "Test did not open the invite link yet."),
        ({"setup_done": False}, "Test did not answer all questions yet."),
    ],
)
def test_what_a_person_looks_for(changes, sentence):
    assert looks_for(add_person(**{"chat_id": 5} | changes)) == sentence


def test_list_shows_the_homes_of_this_week_and_nothing_private(panel, add_home):
    now = timezone.localtime().replace(hour=12)
    person = add_person(name="<b>Anna</b>", income=43_210, birth_year=1987)
    for days_ago in (0, 6, 7):
        add_match(person, add_home(), sent_at=now - timedelta(days=days_ago))
    answer = panel.get("/people/")
    page = text_of(answer)
    assert b"<b>Anna" not in answer.content
    assert '<b class="count">2</b>' in page and f'href="/people/{person.pk}/"' in page
    assert not any(private in page for private in ["43210", "43,210", "1987", str(CHAT)])


def test_no_people_yet(panel):
    assert "Nobody is here yet" in text_of(panel.get("/people/"))


def test_message_goes_before_the_save(telegram, save, monkeypatch):
    seen = []

    def look(person: Person, **values) -> None:
        seen.append((len(telegram.sent()), Person.objects.get().max_rent, values))

    monkeypatch.setattr(people, "save_and_judge", look)
    save(add_person(max_rent=1200), max_rent="900")
    assert seen == [(1, 1200, {"max_rent": 900})]


def test_saving_judges_again_and_tells_what_changed(telegram, save, add_home):
    person = add_person(max_rent=1200, language="nl")
    match = add_match(person, add_home(rent=1000))
    page = save(person, max_rent="900", municipalities=["Rotterdam", "Den Haag"])
    match.refresh_from_db()
    assert not match.fits
    text = telegram.sent()[0]["text"]
    assert "Hoogste huur: € 900" in text and "Den Haag, Rotterdam" in text and "Inkomen" not in text
    assert "Test got a message about the change." in page


def test_change_in_the_chat_at_the_same_time_stays(telegram, save):
    person = add_person(max_rent=1200)

    def in_the_chat() -> None:
        Person.objects.update(max_rent=700, municipalities=["Delft"])

    save(person, meanwhile=in_the_chat, min_bedrooms="2")
    person.refresh_from_db()
    assert (person.max_rent, person.municipalities, person.min_bedrooms) == (700, ["Delft"], 2)
    assert "700" not in telegram.sent()[0]["text"]


def test_failed_message_keeps_the_change(telegram, save):
    person = add_person()
    telegram.failures[CHAT] = (403, {"description": "Forbidden: bot was blocked by the user"})
    assert "did not get the message" in save(person, max_rent="900")
    assert Person.objects.get().max_rent == 900


def test_no_message_without_a_change_for_the_person(telegram, save):
    person = add_person(max_rent=900, birth_year=None)
    assert "Nothing changed." in save(person)
    assert "New name" in save(person, name="New name")
    assert "did not get" not in save(add_person(None, name="Not joined"), max_rent="800")
    assert not telegram.calls


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"name": ""}, "name"),
        ({"people": 0}, "people"),
        ({"people": 9}, "people"),
        ({"min_bedrooms": 5}, "min_bedrooms"),
        ({"people": 1, "children": 1}, "children"),
        ({"municipalities": []}, "municipalities"),
        ({"municipalities": ["Paris"]}, "municipalities"),
        ({"birth_year": 1800}, "birth_year"),
        ({"income": 12}, "income"),
        ({"max_rent": "9"}, "max_rent"),
        ({"language": "fr"}, "language"),
    ],
)
def test_wrong_values_are_refused(telegram, panel, changes, field):
    person = add_person(name="Anna")
    page = f"/people/{person.pk}/"
    answer = panel.post(page, filled_in(panel, page) | changes)
    assert answer.status_code == 200 and field in answer.context["form"].errors
    assert "Nothing is saved yet" in text_of(answer) and "<h1>Anna</h1>" in text_of(answer)
    assert not telegram.calls


def hidden_values(page: str) -> dict[str, list[str]]:
    found = {}
    for name, value in re.findall(r'<input type="hidden" name="(initial-[^"]+)"(?: value="([^"]*)")?', page):
        found.setdefault(name, []).append(value)
    return found


def test_new_towns_stay_after_an_error_in_another_field(telegram, panel):
    person = add_person(municipalities=[])
    page = f"/people/{person.pk}/"
    typed = {"name": "Test", "language": "en", "min_bedrooms": 0, "people": 1, "children": 0}
    typed |= {"municipalities": ["Rotterdam"], "directkans_reminder": "on"}
    refused = panel.post(page, hidden_values(text_of(panel.get(page))) | typed | {"max_rent": 9})
    assert 'data-warn="changed"' in text_of(refused)
    panel.post(page, hidden_values(text_of(refused)) | typed | {"max_rent": 900})
    person.refresh_from_db()
    assert (person.municipalities, person.max_rent) == (["Rotterdam"], 900)


@pytest.mark.parametrize(
    ("opened", "in_the_chat", "typed", "error"),
    [
        ({"people": 3}, {"people": 1}, {"children": 1}, "The number of people is 1."),
        ({"municipalities": []}, {"municipalities": ["Delft"]}, {"max_rent": 900}, None),
    ],
)
def test_check_uses_what_the_chat_changed_meanwhile(telegram, panel, opened, in_the_chat, typed, error):
    page = f"/people/{add_person(**opened).pk}/"
    data = filled_in(panel, page) | typed
    Person.objects.update(**in_the_chat)
    answer = panel.post(page, data)
    assert error in text_of(answer) if error else answer.status_code == 302


def test_page_title_keeps_the_saved_name_until_the_save(panel):
    page = f"/people/{add_person(name='Anna').pk}/"
    answer = panel.post(page, filled_in(panel, page) | {"name": "Other", "people": 0})
    assert "<h1>Anna</h1>" in text_of(answer) and 'value="Other"' in text_of(answer)


def test_all_towns_are_shown_per_site(panel):
    page = text_of(panel.get(f"/people/{add_person().pk}/"))
    assert page.count('type="checkbox" name="municipalities"') == 21
    assert "<legend>Woonnet Rijnmond</legend>" in page and "<legend>Woonnet Haaglanden</legend>" in page


def test_pause_and_resume_work_at_once(telegram, panel, add_home):
    person = add_person()
    match = add_match(person, add_home(rent=1000))
    active = f"/people/{person.pk}/active/"
    assert "Test is paused" in text_of(panel.post(active, {"active": "0"}, follow=True))
    assert not Person.objects.get().active and "Messages: paused" in telegram.sent()[-1]["text"]
    Person.objects.update(max_rent=900)
    assert "Test gets homes again" in text_of(panel.post(active, {"active": "1"}, follow=True))
    match.refresh_from_db()
    assert Person.objects.get().active and not match.fits
    panel.post(active, {"active": "1"})
    assert len(telegram.sent()) == 2


def test_resume_without_towns_promises_no_homes(telegram, panel):
    person = add_person(active=False, municipalities=[])
    page = text_of(panel.post(f"/people/{person.pk}/active/", {"active": "1"}, follow=True))
    assert "gets homes again" not in page and "Choose a town" in page


def test_no_pause_before_the_setup_is_done(telegram, panel):
    person = add_person(setup_done=False)
    assert ">Pause<" not in text_of(panel.get(f"/people/{person.pk}/"))
    panel.post(f"/people/{person.pk}/active/", {"active": "0"})
    assert Person.objects.get().active and not telegram.calls


def test_new_person_gets_a_link_that_is_shown_once(telegram, panel):
    page = text_of(panel.post("/people/new/", {"name": "Anna", "language": "nl"}, follow=True))
    person = Person.objects.get()
    assert (person.name, person.language) == ("Anna", "nl")
    link = f"https://t.me/test_bot?start={person.invite_token}"
    assert link in page
    assert link not in text_of(panel.get(f"/people/{person.pk}/"))


def test_new_link_stops_the_older_one(telegram, panel):
    person = add_person()
    old = person.invite()
    page = text_of(panel.post(f"/people/{person.pk}/invite/", follow=True))
    person.refresh_from_db()
    assert person.invite_token in page and old not in page


def test_link_is_not_shown_on_the_page_of_another_person(telegram, panel):
    anna, bo = add_person(1, name="Anna"), add_person(2, name="Bo")
    panel.post(f"/people/{anna.pk}/invite/")
    anna.refresh_from_db()
    assert anna.invite_token not in text_of(panel.get(f"/people/{bo.pk}/"))
    assert anna.invite_token in text_of(panel.get(f"/people/{anna.pk}/"))


def test_link_without_a_bot_name(panel, monkeypatch):
    monkeypatch.setattr("bot.account.env.telegram_bot_name", "")
    page = text_of(panel.post("/people/new/", {"name": "Anna", "language": "en"}, follow=True))
    assert "Set TELEGRAM_BOT_NAME" in page and Person.objects.exists()


def test_new_person_needs_a_name(panel):
    assert panel.post("/people/new/", {"name": "", "language": "en"}).status_code == 200
    assert not Person.objects.exists()


def test_delete_asks_first_and_then_erases_everything(panel, add_home):
    person = add_person(name="Anna")
    add_match(person, add_home())
    page = f"/people/{person.pk}/delete/"
    assert "Delete Anna?" in text_of(panel.get(page)) and Person.objects.exists()
    assert "Anna is deleted." in text_of(panel.post(page, follow=True))
    assert not Person.objects.exists() and not Match.objects.exists()


@pytest.mark.parametrize("action", ["", "active/", "invite/", "delete/"])
def test_person_who_is_deleted_in_another_tab(telegram, panel, action):
    assert panel.post(f"/people/999/{action}", {"active": "1"}).status_code == 404


@pytest.mark.parametrize("action", ["active/", "invite/"])
def test_opening_an_action_changes_nothing(telegram, panel, action):
    """After a new sign-in, the browser opens the address of the button."""
    person = add_person()
    assert panel.get(f"/people/{person.pk}/{action}").url == f"/people/{person.pk}/"
    person.refresh_from_db()
    assert person.active and not person.invite_token


def test_shows_the_places_of_a_person(panel):
    person = add_person()
    assert "No places. Test adds them in the chat." in text_of(panel.get(f"/people/{person.pk}/"))
    add_place(person)
    add_place(person, "school", address="")
    page = text_of(panel.get(f"/people/{person.pk}/"))
    assert "Work: Coolsingel 40, 3011AD Rotterdam" in page and "School: Location" in page


def test_name_of_a_place_is_escaped(panel):
    person = add_person()
    add_place(person, address="<b>x</b>")
    assert "&lt;b&gt;x&lt;/b&gt;" in panel.get(f"/people/{person.pk}/").content.decode()


def test_saving_the_form_keeps_the_places(save, telegram):
    person = add_person()
    place = add_place(person)
    save(person, max_rent="900")
    assert person.places.get() == place


def test_shows_the_limit_of_a_place(panel):
    person = add_person()
    add_place(person, limit=10)
    page = text_of(panel.get(f"/people/{person.pk}/"))
    assert "Work: Coolsingel 40, 3011AD Rotterdam. Homes further than 10 km are hidden." in page


def test_list_shows_the_kinds_of_places_without_the_address(panel):
    person = add_person()
    add_place(person)
    add_place(person, "school")
    add_place(person, "school", latitude=52)
    page = text_of(panel.get("/people/"))
    assert "Places: Work, School 1 and School 2" in page and "Coolsingel" not in page


def test_list_says_nothing_about_places_that_are_not_there(panel):
    add_person()
    assert "Places:" not in text_of(panel.get("/people/"))


def test_list_asks_all_places_at_once(panel, django_assert_max_num_queries):
    for number in range(1, 6):
        add_place(add_person(number))
    with django_assert_max_num_queries(5):
        panel.get("/people/")


def test_deleting_a_place_asks_first_and_then_tells_the_person(telegram, panel):
    person = add_person(name="Anna")
    work, school = add_place(person), add_place(person, "school")
    page = f"/people/{person.pk}/places/{work.pk}/delete/"
    assert page in text_of(panel.get(f"/people/{person.pk}/"))
    assert "Delete Work: Coolsingel 40, 3011AD Rotterdam?" in text_of(panel.get(page))
    assert person.places.count() == 2
    answer = text_of(panel.post(page, follow=True))
    assert "The place is deleted." in answer and "Anna got a message about the change." in answer
    assert person.places.get() == school
    assert [message["text"] for message in telegram.sent()] == [
        "The admin of this bot changed your settings.\nPlace removed: 💼 Work: Coolsingel 40, 3011AD Rotterdam"
    ]


def test_deleting_a_place_tells_it_in_dutch(telegram, panel):
    person = add_person(language="nl")
    panel.post(f"/people/{person.pk}/places/{add_place(person, address='').pk}/delete/")
    assert telegram.sent()[0]["text"].endswith("Plek verwijderd: 💼 Werk: Locatie")


def test_deleting_a_place_shows_its_homes_again(telegram, panel, add_home):
    person = add_person()
    place = add_place(person, limit=5)
    match = add_match(person, add_home(latitude=52.5, longitude=4.4), fits=False)
    panel.post(f"/people/{person.pk}/places/{place.pk}/delete/")
    match.refresh_from_db()
    assert match.fits


def test_place_of_another_person_is_not_deleted(telegram, panel):
    person, place = add_person(1), add_place(add_person(2))
    assert panel.post(f"/people/{person.pk}/places/{place.pk}/delete/").status_code == 404
    assert place.person.places.exists() and not telegram.sent()


@pytest.mark.parametrize(("limit", "words"), [(5, True), (None, False)])
def test_question_before_deleting_speaks_of_a_limit_only_when_there_is_one(panel, limit, words):
    person = add_person()
    page = f"/people/{person.pk}/places/{add_place(person, limit=limit).pk}/delete/"
    assert ("limit" in text_of(panel.get(page))) == words
