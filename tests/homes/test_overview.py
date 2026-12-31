from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from homes.models import SiteCheck
from homes.overview import OverviewRow, SiteCount, daily_overview
from sites.registry import READERS
from tests.bot.conftest import add_match, add_person

pytestmark = pytest.mark.django_db

AMSTERDAM = ZoneInfo("Europe/Amsterdam")
DAY = date(2027, 1, 5)


def at(hour: int, minute: int = 0, day: date = DAY) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=AMSTERDAM)


def counts(row: OverviewRow) -> dict[str, int]:
    return {site.site: site.count for site in row.sites}


def test_counts_sent_homes_per_day_person_and_site(add_home):
    anna, bo = add_person(1, name="Anna"), add_person(2, name="Bo")
    shared = add_home(site="rijnmond")
    for person, home, day in [
        (anna, shared, DAY),
        (anna, add_home(site="rijnmond"), DAY),
        (anna, add_home(site="haaglanden"), DAY),
        (bo, shared, DAY),
        (bo, add_home(site="haaglanden"), date(2027, 1, 4)),
    ]:
        add_match(person, home, sent_at=at(20, 1, day))
    rows = daily_overview(date(2027, 1, 4), DAY)
    assert [(row.day.day, row.person.name, counts(row), row.total) for row in rows] == [
        (5, "Anna", {"rijnmond": 2, "haaglanden": 1}, 3),
        (5, "Bo", {"rijnmond": 1, "haaglanden": 0}, 1),
        (4, "Anna", {"rijnmond": 0, "haaglanden": 0}, 0),
        (4, "Bo", {"rijnmond": 0, "haaglanden": 1}, 1),
    ]
    assert {row.person for row in daily_overview(DAY, DAY, bo)} == {bo}


@pytest.mark.parametrize("day", [DAY, date(2027, 7, 5)])
def test_home_sent_at_2330_amsterdam_counts_for_that_day(add_home, day):
    person = add_person()
    add_match(person, add_home(), sent_at=at(23, 30, day))
    add_match(person, add_home(), sent_at=at(0, 10, day))
    assert [row.total for row in daily_overview(day, day)] == [2]


def test_hidden_and_unsent_homes_are_not_counted(add_home):
    person = add_person()
    add_match(person, add_home(), fits=False)
    add_match(person, add_home())
    assert [row.total for row in daily_overview(DAY, DAY)] == [0]


def test_paused_person_only_has_rows_with_homes(add_home):
    paused = add_person(active=False)
    add_match(paused, add_home(), sent_at=at(20))
    assert [row.day for row in daily_overview(date(2027, 1, 4), DAY)] == [DAY]


def test_failed_check_marks_only_that_site_and_day():
    add_person()
    SiteCheck.objects.create(site="rijnmond", started_at=at(20, 1), finished_at=at(20, 2), ok=False)
    SiteCheck.objects.create(site="rijnmond", started_at=at(20, 3), finished_at=at(20, 4), ok=True)
    today, yesterday = daily_overview(date(2027, 1, 4), DAY)
    assert today.sites == [SiteCount("rijnmond", 0, True), SiteCount("haaglanden", 0, False)]
    assert not any(site.check_failed for site in yesterday.sites)


def test_new_reader_adds_a_column(monkeypatch):
    add_person()
    monkeypatch.setitem(READERS, "pararius", READERS["rijnmond"])
    assert [site.site for site in daily_overview(DAY, DAY)[0].sites] == ["rijnmond", "haaglanden", "pararius"]
