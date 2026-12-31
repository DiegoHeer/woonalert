from collections.abc import Callable
from html import unescape

import pytest
from django.contrib.auth.models import User
from django.utils import timezone

from homes.models import Match, SiteCheck
from people.models import Person
from tests.bot.conftest import CHAT, add_match, add_person

pytestmark = pytest.mark.django_db(transaction=True)  # messages are sent after a real commit

PERSON = "/old/people/person/"


@pytest.fixture
def panel(client):
    client.force_login(User.objects.create_superuser("admin"))
    return client


@pytest.fixture
def save(panel) -> Callable[..., str]:
    """Save the form of a person, as the admin does, and return the next page."""

    def submit(person: Person | None, **changes) -> str:
        page = f"{PERSON}{person.pk}/change/" if person else f"{PERSON}add/"
        shown = panel.get(page).context["adminform"].form
        data = {name: shown[name].value() for name in shown.fields}
        data = {name: value for name, value in (data | changes).items() if value is not None and value is not False}
        answer = panel.post(page, data)
        assert answer.status_code == 302, answer.context["errors"]
        return text_of(panel.get(answer.url))

    return submit


def text_of(answer) -> str:
    return unescape(answer.content.decode())


def test_people_list_hides_income(panel):
    add_person(name="Anna", income=43_210)
    page = text_of(panel.get(PERSON))
    assert "Anna" in page and "Gets homes" in page
    assert "43210" not in page and "43,210" not in page and "income" not in page.lower()


@pytest.mark.parametrize(
    ("changes", "status"),
    [
        ({"chat_id": None}, "Not joined yet"),
        ({"setup_done": False}, "Setup not finished"),
        ({"active": False}, "Paused"),
    ],
)
def test_people_list_shows_who_gets_no_homes(panel, changes, status):
    add_person(**{"chat_id": 5} | changes)
    assert status in text_of(panel.get(PERSON))


def test_the_person_hears_about_the_change_before_new_homes_can_arrive(telegram, save, monkeypatch):
    seen = []

    def look(person: Person, **values) -> None:
        seen.append((len(telegram.sent()), Person.objects.get().max_rent, values))

    monkeypatch.setattr("people.admin.save_and_judge", look, raising=False)
    save(add_person(max_rent=1200), max_rent="900")
    assert seen == [(1, 1200, {"max_rent": 900})]


def test_saving_preferences_rejudges_and_tells_the_person_what_changed(telegram, save, add_home):
    person = add_person(max_rent=1200, language="nl")
    match = add_match(person, add_home(rent=1000))
    page = save(person, max_rent="900", municipalities=["Rotterdam", "Den Haag"])
    match.refresh_from_db()
    assert not match.fits
    text = telegram.sent()[0]["text"]
    assert "Hoogste huur: € 900" in text and "Den Haag, Rotterdam" in text
    assert "Inkomen" not in text
    assert f"{person} got a message" in page


def test_pause_by_the_admin_is_told_too(telegram, save):
    person = add_person()
    save(person, active=False)
    assert "Messages: paused" in telegram.sent()[0]["text"]
    assert not Person.objects.get().active


def test_failed_message_shows_a_panel_warning_and_keeps_the_change(telegram, save):
    person = add_person()
    telegram.failures[CHAT] = (403, {"description": "Forbidden: bot was blocked by the user"})
    assert "could not be sent" in save(person, max_rent="900")
    assert Person.objects.get().max_rent == 900


def test_saving_without_changed_preferences_sends_nothing(telegram, save):
    person = add_person()
    save(person)
    save(person, name="New name")
    assert not telegram.sent()
    assert Person.objects.get().name == "New name"


def test_person_who_did_not_join_gets_no_message(telegram, save):
    assert "could not" not in save(add_person(chat_id=None), max_rent="900")
    assert not telegram.calls


@pytest.mark.parametrize(
    "changes",
    [
        {"people": 0},
        {"people": 9},
        {"min_bedrooms": 5},
        {"people": 1, "children": 1},
        {"municipalities": []},
        {"birth_year": 1800},
        {"income": 12},
        {"max_rent": "9"},
    ],
)
def test_wrong_preferences_are_refused(telegram, panel, changes):
    person = add_person()
    values = {"name": "Test", "language": "en", "municipalities": ["Rotterdam"], "min_bedrooms": 0}
    data = values | {"people": 2, "children": 0} | changes
    answer = panel.post(f"{PERSON}{person.pk}/change/", data)
    assert answer.status_code == 200 and answer.context["errors"]


def test_new_person_with_an_invite_link(telegram, save):
    page = save(None, name="Anna", people_person_create_invite="1")
    person = Person.objects.get()
    assert f"https://t.me/test_bot?start={person.invite_token}" in page


def test_deleting_a_person_erases_their_data(telegram, panel, add_home):
    person = add_person(name="Anna")
    add_match(person, add_home())
    assert panel.post(f"{PERSON}{person.pk}/delete/", {"post": "yes"}).status_code == 302
    assert not Person.objects.exists() and not Match.objects.exists()
    assert "Anna" not in text_of(panel.get("/old/people/person/")).replace("“Anna”", "")


@pytest.mark.parametrize("model", ["home", "match", "sitecheck"])
def test_homes_matches_and_checks_are_read_only(panel, add_home, model):
    match = add_match(add_person(), add_home(), sent_at=timezone.now())
    check = SiteCheck.objects.create(site="rijnmond", ok=True, finished_at=timezone.now())
    row = {"home": match.home, "match": match, "sitecheck": check}[model]
    assert panel.get(f"/old/homes/{model}/").status_code == 200
    page = f"/old/homes/{model}/{row.pk}/"
    assert panel.get(page + "change/").status_code == 200
    assert panel.post(page + "change/", {}).status_code == 403
    assert panel.post(page + "delete/", {"post": "yes"}).status_code == 403
    assert panel.get(f"/old/homes/{model}/add/").status_code == 403
