from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from django.db.models import Count
from django.db.models.functions import TruncDate
from django.utils import timezone

from homes.models import Match, SiteCheck
from people.models import Person
from sites.registry import READERS

ONE_DAY = timedelta(days=1)


@dataclass(frozen=True)
class SiteCount:
    site: str
    count: int
    check_failed: bool


@dataclass(frozen=True)
class OverviewRow:
    day: date
    person: Person
    sites: list[SiteCount]

    @property
    def total(self) -> int:
        return sum(site.count for site in self.sites)


def daily_overview(start: date, end: date, person: Person | None = None) -> list[OverviewRow]:
    """How many homes each person got per day and site, newest day first."""
    counts, failed = _sent_counts(start, end), _failed_checks(start, end)
    ready = set(Person.objects.ready().values_list("pk", flat=True))
    people = [person] if person else list(Person.objects.order_by("name", "pk"))
    rows = [
        OverviewRow(
            day, who, [SiteCount(site, counts.get((day, who.pk, site), 0), (day, site) in failed) for site in READERS]
        )
        for day in _days_back(start, end)
        for who in people
    ]
    return [row for row in rows if row.total or row.person.pk in ready]


def midnight(day: date) -> datetime:
    return datetime.combine(day, time(), timezone.get_default_timezone())


def _sent_counts(start: date, end: date) -> dict[tuple[date, int, str], int]:
    sent = Match.objects.filter(sent_at__gte=midnight(start), sent_at__lt=midnight(end + ONE_DAY))
    groups = sent.annotate(day=TruncDate("sent_at")).values_list("day", "person", "home__site")
    return {(day, person, site): count for day, person, site, count in groups.annotate(Count("pk")).order_by()}


def _failed_checks(start: date, end: date) -> set[tuple[date, str]]:
    failed = SiteCheck.objects.filter(finished_at__isnull=False, ok=False)
    period = failed.filter(started_at__gte=midnight(start), started_at__lt=midnight(end + ONE_DAY))
    return set(period.annotate(day=TruncDate("started_at")).values_list("day", "site"))


def _days_back(start: date, end: date) -> Iterator[date]:
    while end >= start:
        yield end
        end -= ONE_DAY
