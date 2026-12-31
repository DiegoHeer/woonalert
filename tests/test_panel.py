import re
from collections.abc import Callable
from datetime import timedelta
from html import unescape

import pytest
from django.contrib.auth.models import User
from django.contrib.staticfiles.finders import find
from django.utils import timezone
from django.utils.formats import date_format

from homes import dashboard
from homes.checking import one_at_a_time
from homes.models import Match, SiteCheck
from people.models import Person
from tests.bot.conftest import CHAT, add_match, add_person

pytestmark = pytest.mark.django_db(transaction=True)  # messages are sent after a real commit

PERSON = "/people/person/"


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
    sent_before_homes = []
    monkeypatch.setattr("people.admin.rejudge", lambda person: sent_before_homes.extend(telegram.sent()))
    save(add_person(max_rent=1200), max_rent="900")
    assert len(sent_before_homes) == 1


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
    assert "Anna" not in text_of(panel.get("/people/person/")).replace("“Anna”", "")


def test_check_now_runs_one_site(panel, monkeypatch):
    def check(code: str, wait: bool) -> SiteCheck:
        return SiteCheck.objects.create(site=code, ok=False, error="It is <broken>", finished_at=timezone.now())

    monkeypatch.setattr(dashboard, "run_check", check)
    assert panel.get("/check/rijnmond/").url == "/"  # after a new sign-in the browser asks with GET
    assert not SiteCheck.objects.exists()
    assert panel.post("/check/nowhere/").status_code == 404
    page = panel.post("/check/rijnmond/", follow=True)
    assert SiteCheck.objects.get().site == "rijnmond"
    assert b"<broken>" not in page.content
    assert "It is <broken>" in text_of(page)


def test_check_now_does_not_wait_for_a_running_check(panel, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    with one_at_a_time("rijnmond"):
        page = panel.post("/check/rijnmond/", follow=True)
    assert "is being checked" in text_of(page)
    assert not SiteCheck.objects.exists()


def test_check_now_needs_a_login(client):
    assert client.post("/check/rijnmond/").status_code == 302
    assert not SiteCheck.objects.exists()


def test_count_links_to_those_matches(panel, add_home):
    person = add_person()
    add_match(person, add_home(address="Today 1"), sent_at=timezone.now())
    add_match(person, add_home(address="Other site 1", site="haaglanden"), sent_at=timezone.now())
    add_match(person, add_home(address="Long ago 1"), sent_at=timezone.now() - timedelta(days=3))
    add_match(person, add_home(address="Hidden 1"), fits=False)
    row = next(row for row in panel.get("/").context["overview"]["rows"])
    links = [re.search(r'href="([^"]+)"', cell) for cell in row]
    rijnmond, haaglanden, total = (text_of(panel.get(unescape(link[1]))) for link in links if link)
    assert "Today 1" in rijnmond and "Other site 1" not in rijnmond
    assert "Other site 1" in haaglanden and "Today 1" not in haaglanden
    assert "Today 1" in total and "Other site 1" in total
    assert not any("Long ago 1" in page or "Hidden 1" in page for page in (rijnmond, haaglanden, total))


def test_overview_filter(panel):
    add_person(1, name="Anna")
    bo = add_person(2, name="Bo")
    today = timezone.localdate()
    page = panel.get("/", {"person": bo.pk, "start": today - timedelta(days=2), "end": today})
    rows = page.context["overview"]["rows"]
    days = [date_format(today - timedelta(days=ago), "D j M") for ago in range(3)]
    assert [row[0].replace("\N{NO-BREAK SPACE}", " ") for row in rows] == days
    assert {row[1] for row in rows} == {"Bo"}


@pytest.mark.parametrize(
    ("start", "end", "problem"),
    [
        (0, 1, "before"),
        (91, 0, "Choose days from"),
        (0, -1, "Choose days from"),
        (-2_900_000, -2_900_000, "Choose days"),
    ],
)
def test_overview_filter_refuses_strange_days(panel, start, end, problem):
    today = timezone.localdate()
    chosen = {"start": today - timedelta(days=start), "end": today - timedelta(days=end)}
    assert problem in text_of(panel.get("/", chosen))


def test_start_page_shows_hidden_reason_in_words(panel, add_home):
    person = add_person()
    reasons = [
        {"code": "rent", "values": {"rent": "1200.00", "max": "900.00"}},
        {"code": "age", "values": {"min": 21, "max": 27}},
    ]
    add_match(person, add_home(address="Hidden 1"), fits=False, reasons=reasons)
    add_match(person, add_home(address="Sent 1"), sent_at=timezone.now())
    page = text_of(panel.get("/"))
    assert "Hidden: The rent of €1,200 is above the maximum of €900. · age: 21 to 27" in page
    assert "Sent " in page


@pytest.mark.parametrize("home", [{"online": False}, {"closes_at": timezone.now() - timedelta(minutes=1)}])
def test_home_that_will_never_be_sent_is_shown_as_gone(panel, add_home, home):
    add_match(add_person(), add_home(**home))
    assert "Not sent: the home is gone" in text_of(panel.get("/"))


@pytest.mark.parametrize("model", ["home", "match", "sitecheck"])
def test_homes_matches_and_checks_are_read_only(panel, add_home, model):
    match = add_match(add_person(), add_home(), sent_at=timezone.now())
    check = SiteCheck.objects.create(site="rijnmond", ok=True, finished_at=timezone.now())
    row = {"home": match.home, "match": match, "sitecheck": check}[model]
    assert panel.get(f"/homes/{model}/").status_code == 200
    page = f"/homes/{model}/{row.pk}/"
    assert panel.get(page + "change/").status_code == 200
    assert panel.post(page + "change/", {}).status_code == 403
    assert panel.post(page + "delete/", {"post": "yes"}).status_code == 403
    assert panel.get(f"/homes/{model}/add/").status_code == 403


def test_panel_shows_the_icon_in_the_tab_and_the_menu(panel):
    page = text_of(panel.get("/"))
    link = re.search(r'<link rel="icon"\s+href="([^"]+)"\s+type="image/svg\+xml"', page)
    assert link and f'<img src="{link[1]}"' in page
    assert find("icon.svg")
