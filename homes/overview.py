from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from django.db.models import Count
from django.db.models.functions import TruncDate
from django.utils import timezone

from homes.models import Match
from people.models import Person
from sites.registry import READERS

ONE_DAY = timedelta(days=1)


@dataclass(frozen=True)
class PersonWeek:
    """How many homes one person got per site, on 7 days in a row."""

    person: Person
    sites: dict[str, list[int]]

    @property
    def total(self) -> int:
        return sum(sum(counts) for counts in self.sites.values())


def person_weeks(last: date) -> list[PersonWeek]:
    days, ready = week_days(last), set(Person.objects.ready().values_list("pk", flat=True))
    counts = _sent_counts(days[0], last)
    weeks = [
        PersonWeek(who, {site: [counts.get((day, who.pk, site), 0) for day in days] for site in READERS})
        for who in Person.objects.order_by("name", "pk")
    ]
    return [week for week in weeks if week.total or week.person.pk in ready]


def week_days(last: date) -> list[date]:
    return [last - ONE_DAY * ago for ago in range(6, -1, -1)]


def sent_since(moment: datetime) -> dict[int, int]:
    """The number of homes per person."""
    people = Match.objects.filter(sent_at__gte=moment).values_list("person")
    return dict(people.annotate(Count("pk")).order_by())


def midnight(day: date) -> datetime:
    return datetime.combine(day, time(), timezone.get_default_timezone())


def _sent_counts(start: date, end: date) -> dict[tuple[date, int, str], int]:
    sent = Match.objects.filter(sent_at__gte=midnight(start), sent_at__lt=midnight(end + ONE_DAY))
    groups = sent.annotate(day=TruncDate("sent_at")).values_list("day", "person", "home__site")
    return {(day, person, site): count for day, person, site, count in groups.annotate(Count("pk")).order_by()}
