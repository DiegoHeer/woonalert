import fcntl
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, fields, replace
from datetime import datetime, time, timedelta

import httpx
from django.conf import settings
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone
from loguru import logger

from homes.models import Home, Match, SiteCheck
from homes.rules import judge
from people.models import Person
from sites.base import Found, HomeData, Rule, SiteError, SiteReader, new_client
from sites.registry import READERS

CHECK_TIMES = [time(hour) for hour in (8, 10, 12, 14, 16, 18)] + [time(19, 50), time(20, 1)]
KEEP_UNSEEN = timedelta(days=90)
MAX_FAILED_RULES = 3
RULES_MISSING: Rule = {"name": "De voorwaarden konden niet worden gelezen"}


def run_check(code: str, wait: bool = True) -> SiteCheck:
    """Read one site, store its homes and judge them. A failure is stored, not raised.

    Without `wait`, a check that already runs raises BlockingIOError.
    """
    with one_at_a_time(code, wait):
        return _run_check(code)


@contextmanager
def one_at_a_time(code: str, wait: bool = True) -> Iterator[None]:
    """Let checks of one site wait for each other, also in other processes: an older answer must not win."""
    with (settings.DATA_DIR / f"check-{code}.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX if wait else fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def _run_check(code: str) -> SiteCheck:
    check = SiteCheck.objects.create(site=code)
    try:
        found = _read(READERS[code])
        with transaction.atomic():
            _store(code, found.homes)
            for person in Person.objects.ready():
                _judge(person, Home.objects.filter(site=code, online=True))
        check.ok, check.home_count, check.skipped_count = True, len(found.homes), found.skipped
    except SiteError as error:
        logger.warning("{}: check failed: {}", code, error)
        check.error = str(error)
    except Exception as error:
        logger.exception("{}: check crashed", code)
        check.error = f"{type(error).__name__}: {error}"
    check.finished_at = timezone.now()
    check.save()
    return check


def save_and_judge(person: Person, **values: object) -> None:
    for name, value in values.items():
        setattr(person, name, value)
    with judging_after(person):
        person.save(update_fields=list(values))


@contextmanager
def judging_after(person: Person) -> Iterator[None]:
    """In one step: else the bot can send a home in between that fitted only the old settings."""
    with transaction.atomic():
        yield
        person.refresh_from_db()
        rejudge(person)


def rejudge(person: Person) -> None:
    if Person.objects.ready().filter(pk=person.pk).exists():
        _judge(person, Home.objects.filter(online=True))


def failures_in_a_row(code: str) -> int:
    finished = SiteCheck.objects.filter(site=code, finished_at__isnull=False)
    last_good = finished.filter(ok=True).order_by("-pk").first()
    return finished.filter(pk__gt=last_good.pk if last_good else 0).count()


def delete_old_homes(now: datetime) -> int:
    old = Home.objects.filter(last_seen__lte=now - KEEP_UNSEEN)
    count = old.count()
    old.delete()
    return count


def _read(reader: SiteReader) -> Found:
    with new_client() as client:
        found = reader.fetch(client)
        if not found.homes and Home.objects.filter(site=reader.code, online=True).exists():
            raise SiteError("No homes, but the last check had some")
        return replace(found, homes=_add_rules(reader, client, found.homes)) if reader.rules_per_home else found


def _add_rules(reader: SiteReader, client: httpx.Client, homes: list[HomeData]) -> list[HomeData]:
    stored = {home.external_id: home for home in Home.objects.filter(site=reader.code)}
    known = {id: home for id, home in stored.items() if home.requirements != RULES_MISSING}
    new_first = sorted(homes, key=lambda home: home.external_id in stored)
    complete, failures = [], 0
    for home in new_first:
        if old := known.get(home.external_id):
            home = replace(home, requirements=old.requirements, priorities=old.priorities)
        elif failures >= MAX_FAILED_RULES:
            home = replace(home, requirements=RULES_MISSING)
        else:
            try:
                home = reader.with_rules(client, home)
                failures = 0
            except SiteError as error:
                logger.warning("{}: no rules for home {}: {}", reader.code, home.external_id, error)
                home = replace(home, requirements=RULES_MISSING)
                failures += 1
        complete.append(home)
    return complete


def _store(code: str, found: list[HomeData]) -> None:
    now = timezone.now()
    Home.objects.filter(site=code).update(online=False)
    Home.objects.bulk_create(
        [Home(**Home.values_from(data), last_seen=now) for data in found],
        update_conflicts=True,
        unique_fields=["site", "external_id"],
        update_fields=[*(field.name for field in fields(HomeData)), "last_seen", "online"],
    )


def _judge(person: Person, homes: QuerySet[Home]) -> None:
    now, preferences = timezone.now(), person.preferences()
    waiting = homes.exclude(matches__in=Match.objects.filter(person=person, sent_at__isnull=False))
    Match.objects.bulk_create(
        [Match(person=person, home=home, **asdict(judge(home.to_data(), preferences, now))) for home in waiting],
        update_conflicts=True,
        unique_fields=["person", "home"],
        update_fields=["fits", "reasons", "warnings"],
    )
