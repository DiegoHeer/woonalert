from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pytest

from homes.checking import CHECK_TIMES
from homes.models import Match, SiteCheck
from homes.windows import State, Window, next_check, windows
from tests.bot.conftest import add_match, add_person

pytestmark = pytest.mark.django_db

DAY = date(2027, 1, 5)
SPRING, AUTUMN = date(2027, 3, 28), date(2027, 10, 31)  # the clock changes on these days


def at(hour: int, minute: int = 0, day: date = DAY) -> datetime:
    return datetime.combine(day, time(hour, minute), ZoneInfo("Europe/Amsterdam"))


def check(moment: datetime, ok: bool = True, finished: bool = True, site: str = "rijnmond") -> SiteCheck:
    return SiteCheck.objects.create(site=site, started_at=moment, ok=ok, finished_at=moment if finished else None)


@pytest.fixture
def send(add_home):
    person = add_person()
    return lambda moment, site="rijnmond": add_match(person, add_home(site=site), sent_at=moment)


def window(start: time, now: datetime | None = None) -> Window:
    return next(window for window in windows("rijnmond", DAY, now or at(23)) if window.starts == at(*_parts(start)))


def _parts(moment: time) -> tuple[int, int]:
    return moment.hour, moment.minute


def test_one_window_per_planned_check():
    assert [window.starts for window in windows("rijnmond", DAY, at(12))] == [at(*_parts(each)) for each in CHECK_TIMES]


@pytest.mark.parametrize(
    ("ok", "sent", "state"),
    [
        (True, 0, State.CHECKED),
        (True, 2, State.SENT),
        (False, 0, State.FAILED),
        (False, 1, State.SENT_FAILED),
        (None, 0, State.MISSED),
        (None, 1, State.SENT),
    ],
)
def test_state_of_a_past_window(send, ok, sent, state):
    if ok is not None:
        check(at(10), ok)
    for _ in range(sent):
        send(at(10, 1))
    shown = window(time(10))
    assert (shown.state, shown.sent, len(shown.checks)) == (state, sent, ok is not None)


@pytest.mark.parametrize(
    ("now", "state"),
    [(at(9, 59), State.COMING), (at(10, 4), State.COMING), (at(10, 6), State.MISSED)],
)
def test_window_without_a_check_waits_five_minutes(now, state):
    assert window(time(10), now).state == state


def test_last_finished_check_of_a_window_decides():
    check(at(20, 1), ok=False)
    check(at(20, 3), ok=False)
    check(at(20, 6))
    check(at(21), ok=False, finished=False)
    check(at(20, 7), ok=False, site="haaglanden")
    evening = window(time(20, 1))
    assert evening.state == State.CHECKED
    assert [each.started_at for each in evening.checks] == [at(20, 1), at(20, 3), at(20, 6)]


def test_early_morning_belongs_to_the_first_window(send):
    check(at(7, 30))
    send(at(0, 10))
    assert (window(time(8)).state, window(time(8)).sent) == (State.SENT, 1)


@pytest.mark.parametrize("day", [DAY, SPRING, AUTUMN])
def test_every_home_of_a_day_is_in_exactly_one_window(send, day):
    moments = [(0, 0), (3, 30), (7, 59), (8, 0), (19, 50), (20, 1), (23, 59)]
    for hour, minute in moments:
        send(at(hour, minute, day))
    send(at(23, 59, day.replace(day=day.day - 1)))
    shown = windows("rijnmond", day, at(23, 59, day))
    assert sum(each.sent for each in shown) == len(moments) == Match.objects.count() - 1


def test_next_check():
    assert next_check(at(12)) == at(14)
    assert next_check(at(19, 55)) == at(20, 1)
    assert next_check(at(20, 1)) == at(8, day=date(2027, 1, 6))
