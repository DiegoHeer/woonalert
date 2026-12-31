from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from homes.overview import PersonWeek, person_weeks, sent_since, week_days
from sites.registry import READERS
from tests.bot.conftest import add_match, add_person

pytestmark = pytest.mark.django_db

DAY = date(2027, 1, 5)


def at(hour: int, minute: int = 0, day: date = DAY) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=ZoneInfo("Europe/Amsterdam"))


def test_counts_sent_homes_per_person_site_and_day(add_home):
    bo, anna = add_person(2, name="Bo"), add_person(1, name="Anna")
    shared = add_home(site="rijnmond")
    for person, home, day in [
        (anna, shared, DAY),
        (anna, add_home(site="rijnmond"), DAY),
        (anna, add_home(site="haaglanden"), DAY),
        (bo, shared, DAY),
        (bo, add_home(site="haaglanden"), date(2027, 1, 4)),
        (bo, add_home(site="haaglanden"), date(2026, 12, 29)),
    ]:
        add_match(person, home, sent_at=at(20, 1, day))
    assert person_weeks(DAY) == [
        PersonWeek(anna, {"rijnmond": [0, 0, 0, 0, 0, 0, 2], "haaglanden": [0, 0, 0, 0, 0, 0, 1]}),
        PersonWeek(bo, {"rijnmond": [0, 0, 0, 0, 0, 0, 1], "haaglanden": [0, 0, 0, 0, 0, 1, 0]}),
    ]
    assert person_weeks(DAY)[0].total == 3


def test_week_ends_on_the_chosen_day():
    assert week_days(DAY) == [DAY - timedelta(days=ago) for ago in range(6, -1, -1)]


@pytest.mark.parametrize("day", [DAY, date(2027, 7, 5)])
def test_home_sent_at_2330_amsterdam_counts_for_that_day(add_home, day):
    person = add_person()
    add_match(person, add_home(), sent_at=at(23, 30, day))
    add_match(person, add_home(), sent_at=at(0, 10, day))
    assert person_weeks(day)[0].sites["rijnmond"] == [0, 0, 0, 0, 0, 0, 2]


def test_hidden_and_unsent_homes_are_not_counted(add_home):
    person = add_person()
    add_match(person, add_home(), fits=False)
    add_match(person, add_home())
    assert person_weeks(DAY)[0].total == 0


def test_shows_who_can_get_homes_and_who_got_some(add_home):
    add_person(1, name="Ready")
    add_person(2, name="Paused", active=False)
    add_person(3, name="No towns", municipalities=[])
    add_person(None, name="Invited")
    left = add_person(4, name="Got one, then paused", active=False)
    add_match(left, add_home(), sent_at=at(20, 1))
    assert [week.person.name for week in person_weeks(DAY)] == ["Got one, then paused", "Ready"]


def test_new_reader_adds_a_row(monkeypatch):
    add_person()
    monkeypatch.setitem(READERS, "pararius", READERS["rijnmond"])
    assert list(person_weeks(DAY)[0].sites) == ["rijnmond", "haaglanden", "pararius"]


def test_homes_per_person_since_a_moment(add_home):
    anna, bo = add_person(1), add_person(2)
    add_match(anna, add_home(), sent_at=at(20))
    add_match(anna, add_home(), sent_at=at(12))
    add_match(bo, add_home(), sent_at=at(11))
    assert sent_since(at(12)) == {anna.pk: 2}
