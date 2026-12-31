from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from enum import StrEnum

from django.utils import timezone

from homes.checking import CHECK_TIMES
from homes.models import Match, SiteCheck
from homes.overview import ONE_DAY, midnight

LATE_AFTER = timedelta(minutes=5)


class State(StrEnum):
    SENT = "sent"
    FAILED = "failed"
    SENT_FAILED = "sent-failed"
    CHECKED = "checked"
    MISSED = "missed"
    COMING = "coming"


@dataclass
class Window:
    """What happened from one planned check until the next one."""

    starts: datetime
    state: State = State.COMING
    sent: int = 0
    checks: list[SiteCheck] = field(default_factory=list)


def windows(site: str, day: date, now: datetime) -> list[Window]:
    shown = [Window(moment) for moment in _planned(day)]

    def window_of(moment: datetime) -> Window:
        """Before the first planned check, a moment belongs to the first window."""
        return shown[max(bisect_right(shown, moment, key=lambda window: window.starts) - 1, 0)]

    start, end = midnight(day), midnight(day + ONE_DAY)
    sent = Match.objects.filter(home__site=site, sent_at__gte=start, sent_at__lt=end)
    for sent_at in sent.values_list("sent_at", flat=True):
        window_of(sent_at).sent += 1
    checks = SiteCheck.objects.filter(site=site, started_at__gte=start, started_at__lt=end, finished_at__isnull=False)
    for check in checks.order_by("started_at", "pk"):
        window_of(check.started_at).checks.append(check)
    for window in shown:
        window.state = _state(window, now)
    return shown


def next_check(now: datetime) -> datetime:
    today = timezone.localdate(now)
    return next(moment for moment in _planned(today) + _planned(today + ONE_DAY) if moment > now)


def _planned(day: date) -> list[datetime]:
    return [datetime.combine(day, moment, timezone.get_default_timezone()) for moment in CHECK_TIMES]


def _state(window: Window, now: datetime) -> State:
    failed = bool(window.checks) and not window.checks[-1].ok
    if window.sent:
        return State.SENT_FAILED if failed else State.SENT
    if window.checks:
        return State.FAILED if failed else State.CHECKED
    return State.MISSED if now > window.starts + LATE_AFTER else State.COMING
