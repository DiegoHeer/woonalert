from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from threading import Event, Thread

import pytest
from django.utils import timezone

from homes.checking import delete_old_homes, failures_in_a_row, one_at_a_time, rejudge, run_check, save_and_judge
from homes.models import Home, Match, SiteCheck
from people.models import Person
from sites.base import Allocation, Found, HomeData, SiteError, SiteReader
from sites.registry import READERS

pytestmark = pytest.mark.django_db

HOME = HomeData(
    site="fake",
    external_id="1",
    url="https://example.com/1",
    address="Voorbeeldstraat 1",
    place="Rotterdam",
    municipality="Rotterdam",
    rent=Decimal("900.00"),
    bedrooms=2,
    allocation=Allocation.LOTTERY,
)
OTHER = replace(HOME, external_id="2", address="Voorbeeldstraat 2", rent=Decimal("1200.00"))


class FakeSite(SiteReader):
    code = "fake"
    name = "Fake"
    municipalities = ("Rotterdam",)
    rules_per_home = True

    def __init__(self) -> None:
        self.homes = [HOME]
        self.skipped = 0
        self.error: SiteError | None = None
        self.rules_error: SiteError | None = None
        self.asked_rules: list[str] = []

    def fetch(self, client) -> Found:
        if self.error:
            raise self.error
        return Found(self.homes, self.skipped)

    def with_rules(self, client, home):
        self.asked_rules.append(home.external_id)
        if self.rules_error:
            raise self.rules_error
        return replace(home, requirements={"min_people": 1})


@pytest.fixture
def site(monkeypatch) -> FakeSite:
    fake = FakeSite()
    monkeypatch.setitem(READERS, "fake", fake)
    return fake


@pytest.fixture
def person() -> Person:
    return add_person(1)


def add_person(chat_id: int | None, **changes) -> Person:
    values = {
        "name": "Test",
        "setup_done": True,
        "municipalities": ["Rotterdam"],
        "max_rent": 1000,
        "income": 45_000,
        "birth_year": 1990,
    }
    return Person.objects.create(chat_id=chat_id, **values | changes)


def test_new_home_creates_a_match_per_person(site, person):
    add_person(2, max_rent=800)
    check = run_check("fake")
    assert (check.ok, check.home_count, check.error) == (True, 1, "")
    assert check.finished_at
    assert dict(Match.objects.values_list("person__chat_id", "fits")) == {1: True, 2: False}


def test_match_says_why_a_home_is_hidden(site):
    add_person(1, max_rent=800)
    run_check("fake")
    assert Match.objects.get().reasons == [{"code": "rent", "values": {"rent": "900.00", "max": "800.00"}}]


def test_second_check_creates_nothing_new(site, person):
    run_check("fake")
    first = Match.objects.get()
    run_check("fake")
    assert Match.objects.get().created_at == first.created_at
    assert Home.objects.count() == 1


def test_changed_home_is_judged_again(site, person):
    site.homes = [OTHER]
    run_check("fake")
    site.homes = [replace(OTHER, rent=Decimal("950.00"))]
    run_check("fake")
    assert Match.objects.get().fits


def test_rules_are_fetched_once_per_home(site, person):
    run_check("fake")
    site.homes = [HOME, OTHER]
    run_check("fake")
    assert site.asked_rules == ["1", "2"]
    assert Home.objects.get(external_id="1").requirements == {"min_people": 1}


def test_rules_that_come_with_the_list_are_updated(site, person):
    site.rules_per_home = False
    run_check("fake")
    site.homes = [replace(HOME, requirements={"min_people": 3})]
    run_check("fake")
    assert not Match.objects.get().fits


def test_next_check_adds_the_position_to_a_stored_home(site):
    run_check("fake")
    site.homes = [replace(HOME, latitude=51.9, longitude=4.4)]
    run_check("fake")
    home = Home.objects.get()
    assert (home.latitude, home.longitude) == (51.9, 4.4)


def test_missing_home_goes_offline_and_can_return(site, person):
    run_check("fake")
    site.homes = [OTHER]
    run_check("fake")
    assert not Home.objects.get(external_id="1").online
    site.homes = [HOME, OTHER]
    run_check("fake")
    assert Home.objects.get(external_id="1").online


def test_only_homes_of_this_site_go_offline(site):
    elsewhere = Home.objects.create(**Home.values_from(replace(HOME, site="other")))
    run_check("fake")
    elsewhere.refresh_from_db()
    assert elsewhere.online


def test_failed_site_changes_no_homes(site, person):
    run_check("fake")
    site.error = SiteError("no answer")
    check = run_check("fake")
    assert (check.ok, check.error) == (False, "no answer")
    assert Home.objects.get().online


def test_zero_homes_after_some_is_a_failure(site, person):
    run_check("fake")
    site.homes = []
    assert not run_check("fake").ok
    assert Home.objects.get().online


def test_zero_homes_on_a_new_site_is_fine(site):
    site.homes = []
    assert run_check("fake").ok


def test_unreadable_homes_are_counted(site):
    site.skipped = 1
    assert run_check("fake").skipped_count == 1


def test_failed_rules_request_keeps_home_with_warning_and_retries_next_check(site, person):
    site.rules_error = SiteError("no rules")
    assert run_check("fake").ok
    match = Match.objects.get()
    assert (match.fits, [note["code"] for note in match.warnings]) == (True, ["unknown_condition"])
    site.rules_error = None
    run_check("fake")
    assert site.asked_rules == ["1", "1"]
    assert Match.objects.get().warnings == []


def test_stops_asking_for_rules_when_the_site_keeps_failing(site):
    site.homes = [replace(HOME, external_id=str(number)) for number in range(10)]
    site.rules_error = SiteError("no rules")
    run_check("fake")
    assert len(site.asked_rules) == 3
    assert Home.objects.count() == 10


def test_homes_that_keep_failing_do_not_block_new_homes(site):
    site.homes = [replace(HOME, external_id=f"bad{number}") for number in range(3)]
    site.rules_error = SiteError("no rules")
    run_check("fake")
    site.asked_rules.clear()
    site.homes = [*site.homes, replace(HOME, external_id="new")]
    run_check("fake")
    assert site.asked_rules[0] == "new"


def test_only_failures_in_a_row_stop_the_questions(site, monkeypatch):
    def fail_for_even_homes(client, home):
        if int(home.external_id) % 2 == 0:
            raise SiteError("no rules")
        return replace(home, requirements={"min_people": 1})

    monkeypatch.setattr(site, "with_rules", fail_for_even_homes)
    site.homes = [replace(HOME, external_id=str(number)) for number in range(10)]
    run_check("fake")
    assert Home.objects.filter(requirements={"min_people": 1}).count() == 5


def test_unexpected_crash_is_stored_as_a_failed_check(site, monkeypatch):
    monkeypatch.setattr(site, "fetch", lambda _: 1 / 0)
    check = run_check("fake")
    assert (check.ok, check.error) == (False, "ZeroDivisionError: division by zero")
    assert failures_in_a_row("fake") == 1


def test_rejudge_adds_newly_fitting_homes(site, person):
    site.homes = [HOME, OTHER]
    run_check("fake")
    person.max_rent = 1300
    person.save()
    rejudge(person)
    assert set(Match.objects.values_list("home__external_id", "fits")) == {("1", True), ("2", True)}


def test_rejudge_leaves_sent_matches(site, person):
    run_check("fake")
    Match.objects.update(sent_at=timezone.now())
    person.max_rent = 100
    person.save()
    rejudge(person)
    assert Match.objects.get().fits


def test_rejudge_skips_offline_homes(site, person):
    Home.objects.create(**Home.values_from(HOME), online=False)
    rejudge(person)
    assert not Match.objects.exists()


@pytest.mark.parametrize(
    "change", [{"chat_id": None}, {"active": False}, {"municipalities": []}, {"setup_done": False}]
)
def test_person_who_is_not_ready_gets_no_matches(site, change):
    person = add_person(**{"chat_id": 1} | change)
    run_check("fake")
    rejudge(person)
    assert not Match.objects.exists()


def test_failures_are_counted_since_the_last_good_check(site):
    for ok in (False, True, False, False):
        SiteCheck.objects.create(site="fake", ok=ok, finished_at=timezone.now())
    SiteCheck.objects.create(site="other", ok=False, finished_at=timezone.now())
    SiteCheck.objects.create(site="fake", ok=False)
    assert failures_in_a_row("fake") == 2


def test_homes_unseen_for_90_days_are_deleted():
    now = datetime(2027, 6, 1, 3, 0, tzinfo=UTC)
    for days in (89, 90):
        data = replace(HOME, external_id=str(days))
        Home.objects.create(**Home.values_from(data), last_seen=now - timedelta(days=days))
    assert delete_old_homes(now) == 1
    assert Home.objects.get().external_id == "89"


def test_checks_of_one_site_wait_for_each_other(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    started = {code: Event() for code in ("fake", "other")}

    def check(code: str) -> None:
        with one_at_a_time(code):
            started[code].set()

    with one_at_a_time("fake"):
        for code in started:
            Thread(target=check, args=[code]).start()
        assert started["other"].wait(5)
        assert not started["fake"].wait(0.3)
    assert started["fake"].wait(5)


def test_a_change_is_not_saved_when_its_homes_cannot_be_judged(person, monkeypatch):
    def crash(*_args) -> None:
        raise RuntimeError

    monkeypatch.setattr("homes.checking._judge", crash)
    with pytest.raises(RuntimeError):
        save_and_judge(person, max_rent=500)
    assert Person.objects.get().max_rent != 500


def test_save_and_judge_uses_what_the_person_changed_elsewhere_meanwhile(add_home):
    person = Person.objects.create(name="Test", chat_id=1, setup_done=True, municipalities=["Rotterdam"], people=1)
    match = Match.objects.create(person=person, home=add_home(rent=1000), fits=True)
    Person.objects.update(max_rent=900)
    save_and_judge(person, min_bedrooms=0)
    match.refresh_from_db()
    assert not match.fits
