"""What the Today page shows."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from django.db.models import Max, Prefetch, QuerySet
from django.utils import timezone
from django.utils.formats import date_format

from homes.checking import KEEP_UNSEEN
from homes.models import Home, Match, SiteCheck
from homes.overview import ONE_DAY
from homes.windows import Window, next_check, windows
from sites.base import SiteReader
from sites.registry import READERS

LAST_HOMES = 5
WEEK = timedelta(days=7)


@dataclass(frozen=True)
class SiteDay:
    reader: SiteReader
    online: int
    windows: list[Window]


@dataclass(frozen=True)
class Day:
    date: date
    now: datetime

    @classmethod
    def chosen(cls, text: str) -> Day:
        """A day that is unknown, in the future or already deleted becomes today."""
        now = timezone.localtime()
        try:
            chosen = date.fromisoformat(text)
        except ValueError:
            chosen = now.date()
        return cls(chosen if now.date() - KEEP_UNSEEN <= chosen <= now.date() else now.date(), now)

    @property
    def is_today(self) -> bool:
        return self.date == self.now.date()

    @property
    def short(self) -> str:
        return date_format(self.date, "D j M")

    @property
    def before(self) -> date | None:
        return self._moved(-ONE_DAY)

    @property
    def after(self) -> date | None:
        return self._moved(ONE_DAY)

    @property
    def week_before(self) -> date | None:
        return self._moved(-WEEK)

    @property
    def week_after(self) -> date | None:
        return self._moved(WEEK)

    def _moved(self, step: timedelta) -> date | None:
        """The nearest day that can be shown, or nothing at the end."""
        moved = min(max(self.date + step, self.now.date() - KEEP_UNSEEN), self.now.date())
        return moved if moved != self.date else None


def site_days(day: Day) -> list[SiteDay]:
    return [
        SiteDay(reader, Home.objects.filter(site=code).not_gone().count(), windows(code, day.date, day.now))
        for code, reader in READERS.items()
    ]


def title(day: Day, sites: list[SiteDay]) -> str:
    count = sum(window.sent for site in sites for window in site.windows)
    homes = {0: "No homes", 1: "1 home"}.get(count, f"{count} homes")
    return f"{homes} sent " + ("today" if day.is_today else f"on {day.short}")


def status_lines(day: Day, sites: list[SiteDay]) -> Iterator[str]:
    failed = sum(not check.ok for site in sites for window in site.windows for check in window.checks)
    if not day.is_today:
        yield {0: "No check failed.", 1: "1 check failed."}.get(failed, f"{failed} checks failed.")
        return
    problems = [problem for site in sites if (problem := _problem(site.reader, day.now.date()))]
    yield from problems or ["Both sites work." if len(sites) == 2 else "All sites work."]
    yield f"Next check at {date_format(timezone.localtime(next_check(day.now)), 'H:i')}."


def last_homes_sent() -> QuerySet[Home]:
    sent = Match.objects.filter(sent_at__isnull=False).select_related("person").order_by("person__name", "person")
    sent = sent.prefetch_related("person__places")
    homes = Home.objects.annotate(last_sent=Max("matches__sent_at")).filter(last_sent__isnull=False)
    return homes.order_by("-last_sent", "-pk").prefetch_related(Prefetch("matches", sent, "shown_matches"))[:LAST_HOMES]


def _problem(reader: SiteReader, today: date) -> str | None:
    last = SiteCheck.objects.filter(site=reader.code, finished_at__isnull=False).order_by("-pk").first()
    if not last:
        return f"{reader.name} was not checked yet."
    if last.ok:
        return None
    moment = timezone.localtime(last.started_at)
    when = date_format(moment, "H:i" if moment.date() == today else "D j M H:i")
    return f"{reader.name} does not work. The last check failed at {when}."
