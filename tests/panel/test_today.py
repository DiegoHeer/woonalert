import re
from datetime import timedelta

import pytest
from django.contrib.staticfiles.finders import find
from django.utils import timezone
from django.utils.formats import date_format

from homes.checking import one_at_a_time
from homes.models import SiteCheck
from panel import views
from panel.templatetags.panel import heat
from tests.bot.conftest import add_match, add_person
from tests.panel.conftest import text_of

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def noon(monkeypatch):
    now = timezone.localtime().replace(hour=12, minute=30, second=0, microsecond=0)
    monkeypatch.setattr(timezone, "now", lambda: now)
    return now


@pytest.fixture
def check(noon):
    def add(hour: int, ok: bool = True, site: str = "rijnmond", days_ago: int = 0, **values) -> SiteCheck:
        moment = noon.replace(hour=hour, minute=0) - timedelta(days=days_ago)
        return SiteCheck.objects.create(site=site, started_at=moment, finished_at=moment, ok=ok, **values)

    return add


@pytest.mark.parametrize(("count", "homes"), [(0, "No homes"), (1, "1 home"), (2, "2 homes")])
@pytest.mark.parametrize("days_ago", [0, 1])
def test_title_counts_the_homes_of_the_day(panel, add_home, noon, count, homes, days_ago):
    moment = noon - timedelta(days=days_ago)
    person = add_person()
    add_match(person, add_home(), sent_at=noon - timedelta(days=2))
    for site in ["rijnmond", "haaglanden"][:count]:
        add_match(person, add_home(site=site), sent_at=moment)
    when = f"on {date_format(moment, 'D j M')}" if days_ago else "today"
    assert f"<h1>{homes} sent {when}</h1>" in text_of(panel.get("/", {"day": moment.date()}))


def test_nothing_at_all_is_a_normal_page(panel):
    page = text_of(panel.get("/"))
    assert "No homes sent today" in page and "Nobody can get homes yet" in page and "No homes were sent yet." in page
    assert "Woonnet Rijnmond was not checked yet." in page


@pytest.mark.parametrize("day", ["x", "2027-02-30", "", "9999-12-31", "0001-01-01"])
def test_strange_days_become_today(panel, day):
    assert "sent today" in text_of(panel.get("/", {"day": day}))


@pytest.mark.parametrize(("days_ago", "shown"), [(-1, False), (1, True), (90, True), (91, False)])
def test_days_until_90_days_ago(panel, noon, days_ago, shown):
    day = noon.date() - timedelta(days=days_ago)
    assert (f"sent on {date_format(day, 'D j M')}" in text_of(panel.get("/", {"day": day}))) == shown


def test_arrows_stop_at_the_first_and_last_day(panel, noon):
    today, oldest = noon.date(), noon.date() - timedelta(days=90)
    page = text_of(panel.get("/"))
    assert f"?day={today - timedelta(days=1)}" in page and f"?day={today - timedelta(days=7)}" in page
    assert "The next" not in page
    page = text_of(panel.get("/", {"day": oldest + timedelta(days=2)}))
    assert f'?day={oldest}" aria-label="The week before"' in page
    assert "before" not in re.findall(r'aria-label="(.+?)"', text_of(panel.get("/", {"day": oldest})))


def test_a_site_works_when_its_last_check_was_good(panel, check):
    check(8, ok=False)
    check(10)
    check(10, site="haaglanden")
    page = text_of(panel.get("/"))
    assert "Both sites work." in page and "Next check at 14:00." in page
    check(12, ok=False, error="It is <broken>")
    page = text_of(panel.get("/"))
    assert "Woonnet Rijnmond does not work. The last check failed at 12:00." in page
    assert "Both sites work" not in page


def test_another_day_says_how_many_checks_failed(panel, check, noon):
    yesterday = {"day": noon.date() - timedelta(days=1)}
    assert "No check failed." in text_of(panel.get("/", yesterday))
    check(8, ok=False, days_ago=1)
    check(10, ok=False, days_ago=1, site="haaglanden")
    page = text_of(panel.get("/", yesterday))
    assert "2 checks failed." in page and "Next check" not in page and "Check now" not in page


def test_a_window_opens_its_checks(panel, check):
    check(10, ok=False, error="It is <broken>")
    check(12, home_count=68, skipped_count=2)
    answer = panel.get("/")
    assert b"<broken>" not in answer.content
    page = text_of(answer)
    assert "Failed: It is <broken>" in page and "68 homes online, 2 could not be read" in page
    for target in re.findall(r'popovertarget="([^"]+)"', page):
        assert page.count(f'id="{target}"') == 1


def test_table_has_one_row_per_site_with_links_to_those_homes(panel, add_home, noon):
    person = add_person(name="<b>Anna</b>")
    for days_ago in (0, 0, 1):
        add_match(person, add_home(), sent_at=noon - timedelta(days=days_ago))
    add_person(2, name="Bo")
    answer = panel.get("/")
    assert b"<b>Anna" not in answer.content
    page = text_of(answer)
    links = re.findall(r'href="(/homes/\?[^"]+)"[^>]*>(\d+)</a>', page)
    today, yesterday = noon.date(), noon.date() - timedelta(days=1)
    assert links == [
        (f"/homes/?person={person.pk}&day={yesterday}&site=rijnmond&result=sent", "1"),
        (f"/homes/?person={person.pk}&day={today}&site=rijnmond&result=sent", "2"),
    ]
    rows = [re.sub(r"<[^>]+>", " ", row).split() for row in re.findall(r"<tr.*?</tr>", page, re.DOTALL)]
    assert rows[2:] == [["Rijnmond", *"0000012", "3"], ["Haaglanden", *"0000000", "0"], ["Bo", "0"]]


@pytest.mark.parametrize(("count", "step"), [(0, 0), (1, 1), (2, 1), (3, 2), (5, 2), (6, 3), (9, 3), (10, 4), (250, 4)])
def test_color_follows_the_number_of_homes(count, step):
    assert heat(count) == step


def lines(page: str) -> list[str]:
    found = re.findall(r'<p class="line">(.+?)</p>', page, re.DOTALL)
    return [" ".join(re.sub(r"<[^>]+>", "", line).split()) for line in found]


def test_last_homes_sent_says_who_got_them_and_what_they_answered(panel, add_home, noon):
    bo, anna, chris, emre = (
        add_person(number, name=name) for number, name in enumerate(["Bo", "Anna", "Chris", "Emre"])
    )
    home = add_home()
    add_match(bo, home, sent_at=noon, answer="applied")
    add_match(anna, home, sent_at=noon, answer="not_for_me")
    add_match(chris, home, sent_at=noon - timedelta(days=1), answer="applied")
    add_match(emre, home, fits=False, reasons=[{"code": "town", "values": {"town": "Ridderkerk"}}])
    page = text_of(panel.get("/"))
    yesterday = date_format(noon - timedelta(days=1), "D j M")
    assert lines(page) == [
        f"Sent {yesterday} 12:30 to Chris.",
        "Sent 12:30 to Anna and Bo.",
        'Bo and Chris applied. Anna said "Not for me".',
    ]


def test_last_homes_sent_are_the_five_last_ones_that_were_sent(panel, add_home, noon):
    person, other = add_person(), add_person(2)
    for number in range(6):
        home = add_home(address=f"Straat {number}")
        add_match(person, home, sent_at=noon - timedelta(hours=number))
        add_match(other, home, sent_at=noon - timedelta(hours=number))
    add_match(person, add_home(address="Waiting"))
    add_match(person, add_home(address="Hidden"), fits=False)
    page = text_of(panel.get("/"))
    assert re.findall(r"<h3>(Straat \d|Waiting|Hidden),", page) == [f"Straat {number}" for number in range(5)]


def test_name_in_a_sentence_is_safe(panel, add_home, noon):
    add_match(add_person(name="<b>Anna</b>"), add_home(), sent_at=noon, answer="applied")
    assert b"<b>Anna" not in panel.get("/").content


@pytest.mark.parametrize("home", [{"online": False}, {"closes_at": timezone.now() - timedelta(days=1)}])
def test_a_sent_home_that_is_gone(panel, add_home, noon, home):
    add_match(add_person(), add_home(**home), sent_at=noon)
    assert "No longer online" in text_of(panel.get("/"))


def test_check_now_runs_one_site(panel, monkeypatch):
    def failed(code: str, wait: bool) -> SiteCheck:
        return SiteCheck.objects.create(site=code, ok=False, error="It is <broken>", finished_at=timezone.now())

    monkeypatch.setattr(views, "run_check", failed)
    assert panel.get("/check/rijnmond/").url == "/"  # after a new sign-in the browser asks with GET
    assert not SiteCheck.objects.exists()
    assert panel.post("/check/nowhere/").status_code == 404
    page = panel.post("/check/rijnmond/", follow=True)
    assert SiteCheck.objects.get().site == "rijnmond"
    assert b"<broken>" not in page.content
    assert "Woonnet Rijnmond failed: It is <broken>" in text_of(page)


def test_check_now_says_that_it_worked(panel, monkeypatch):
    monkeypatch.setattr(views, "run_check", lambda code, wait: SiteCheck(site=code, ok=True, home_count=68))
    assert "Woonnet Rijnmond works: 68 homes online." in text_of(panel.post("/check/rijnmond/", follow=True))


def test_check_now_does_not_wait_for_a_running_check(panel, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    with one_at_a_time("rijnmond"):
        page = panel.post("/check/rijnmond/", follow=True)
    assert "is being checked" in text_of(page)
    assert not SiteCheck.objects.exists()


def test_page_has_the_icon_and_loads_nothing_from_other_servers(panel, add_home):
    add_match(add_person(), add_home(photo_url="https://example.com/photo.jpg"), sent_at=timezone.now())
    page = text_of(panel.get("/"))
    assert '<link rel="icon" href="/static/icon.svg"' in page and find("icon.svg")
    assert re.findall(r'(?:src|<link[^>]+href)="(https?:[^"]+)"', page) == ["https://example.com/photo.jpg"]
