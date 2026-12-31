from dataclasses import fields
from typing import Any

from django.db import models
from django.utils import timezone

from homes.distance import Point
from people.models import Person
from sites.base import Allocation, HomeData


class HomeQuerySet(models.QuerySet):
    def not_gone(self) -> HomeQuerySet:
        return self.filter(online=True).exclude(closes_at__lte=timezone.now())


class Home(models.Model):
    site = models.CharField(max_length=30)
    external_id = models.CharField(max_length=200)
    url = models.URLField(max_length=500)
    address = models.CharField(max_length=200)
    place = models.CharField(max_length=100)
    municipality = models.CharField(max_length=100, null=True)
    rent = models.DecimalField(max_digits=8, decimal_places=2, null=True)
    bedrooms = models.PositiveSmallIntegerField(null=True)
    allocation = models.CharField(max_length=20, choices=[(kind.value, kind.name) for kind in Allocation])
    min_age = models.PositiveSmallIntegerField(null=True)
    max_age = models.PositiveSmallIntegerField(null=True)
    large_family = models.BooleanField(default=False)
    other_groups = models.JSONField(default=list)
    requirements = models.JSONField(null=True)
    priorities = models.JSONField(null=True)
    published_at = models.DateTimeField(null=True)
    closes_at = models.DateTimeField(null=True)
    photo_url = models.URLField(max_length=500, null=True)
    latitude = models.FloatField(null=True)
    longitude = models.FloatField(null=True)

    first_seen = models.DateTimeField(default=timezone.now)
    last_seen = models.DateTimeField(default=timezone.now, db_index=True)
    online = models.BooleanField(default=True, db_index=True)

    objects = HomeQuerySet.as_manager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["site", "external_id"], name="one_home_per_site_id")]

    def __str__(self) -> str:
        return f"{self.address}, {self.place}"

    @property
    def gone(self) -> bool:
        return not self.online or (self.closes_at is not None and self.closes_at <= timezone.now())

    @property
    def point(self) -> Point | None:
        return None if self.latitude is None or self.longitude is None else (self.latitude, self.longitude)

    @staticmethod
    def values_from(data: HomeData) -> dict[str, Any]:
        return {field.name: getattr(data, field.name) for field in fields(HomeData)}

    def to_data(self) -> HomeData:
        values = {field.name: getattr(self, field.name) for field in fields(HomeData)}
        return HomeData(
            **values | {"allocation": Allocation(self.allocation), "other_groups": tuple(self.other_groups)}
        )


class SiteCheck(models.Model):
    site = models.CharField(max_length=30)
    started_at = models.DateTimeField(default=timezone.now, db_index=True)
    finished_at = models.DateTimeField(null=True)
    ok = models.BooleanField(default=False)
    home_count = models.PositiveIntegerField(default=0)
    skipped_count = models.PositiveIntegerField(default=0)
    error = models.TextField(blank=True)
    reported = models.BooleanField(default=False)  # the admin got a message about this check

    def __str__(self) -> str:
        return f"{self.site} {self.started_at:%Y-%m-%d %H:%M}"


class Match(models.Model):
    class Answer(models.TextChoices):
        NONE = "", "No answer"
        APPLIED = "applied", "Applied"
        NOT_FOR_ME = "not_for_me", "Not for me"

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="matches")
    home = models.ForeignKey(Home, on_delete=models.CASCADE, related_name="matches")
    fits = models.BooleanField()
    reasons = models.JSONField(default=list)
    warnings = models.JSONField(default=list)
    created_at = models.DateTimeField(default=timezone.now)
    sent_at = models.DateTimeField(null=True, db_index=True)
    answer = models.CharField(max_length=10, choices=Answer, default=Answer.NONE, blank=True)

    class Meta:
        verbose_name_plural = "matches"
        constraints = [models.UniqueConstraint(fields=["person", "home"], name="one_match_per_person_and_home")]

    def __str__(self) -> str:
        return f"{self.person} / {self.home}"
