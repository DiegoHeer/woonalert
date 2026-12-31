import secrets
from collections import Counter
from itertools import count

from django.core.exceptions import ImproperlyConfigured
from django.db import models

from bot.account import account
from homes.distance import Point
from homes.rules import PlaceLimit, Preferences

MOST_PLACES = 5


class PersonQuerySet(models.QuerySet):
    def ready(self) -> PersonQuerySet:
        return self.filter(active=True, setup_done=True, chat_id__isnull=False).exclude(municipalities=[])


class Person(models.Model):
    class Language(models.TextChoices):
        ENGLISH = "en", "English"
        DUTCH = "nl", "Nederlands"

    name = models.CharField(max_length=100)
    invite_token = models.CharField(max_length=64, unique=True, null=True, blank=True, editable=False)
    chat_id = models.BigIntegerField(unique=True, null=True, blank=True, editable=False)
    language = models.CharField(max_length=2, choices=Language, default=Language.ENGLISH)
    active = models.BooleanField(default=True)
    setup_done = models.BooleanField(default=False, editable=False)
    asking = models.CharField(max_length=30, blank=True, editable=False)

    municipalities = models.JSONField(default=list, blank=True)
    max_rent = models.DecimalField("highest rent", max_digits=7, decimal_places=2, null=True, blank=True)
    min_bedrooms = models.PositiveSmallIntegerField("fewest bedrooms", default=0)
    income = models.PositiveIntegerField("yearly gross income", null=True, blank=True)
    people = models.PositiveSmallIntegerField("people in the home", default=1)
    children = models.PositiveSmallIntegerField("children under 18", default=0)
    birth_year = models.PositiveSmallIntegerField(null=True, blank=True)
    directkans_reminder = models.BooleanField("DirectKans reminder", default=True)

    objects = PersonQuerySet.as_manager()

    class Meta:
        verbose_name_plural = "people"

    def __str__(self) -> str:
        return self.name

    def invite(self) -> str:
        """Make a new invite link. It works once, stops older links, and can move a person to another chat."""
        bot = account()
        if bot is None:
            raise ImproperlyConfigured("connect your Telegram bot first")
        if not bot.name:
            raise ImproperlyConfigured("Set TELEGRAM_BOT_NAME")
        self.invite_token = secrets.token_urlsafe(16)
        self.save(update_fields=["invite_token"])
        return f"https://t.me/{bot.name}?start={self.invite_token}"

    def numbered_places(self) -> list[tuple[Place, int | None]]:
        """Each place, with a number when the person has more places of that kind."""
        places = list(self.places.all())
        total = Counter(place.kind for place in places)
        numbers = {kind: count(1) for kind in total}
        return [(place, next(numbers[place.kind]) if total[place.kind] > 1 else None) for place in places]

    def preferences(self) -> Preferences:
        return Preferences(
            municipalities=frozenset(self.municipalities),
            max_rent=self.max_rent,
            min_bedrooms=self.min_bedrooms,
            income=self.income,
            people=self.people,
            children=self.children,
            birth_year=self.birth_year,
            places=tuple(
                PlaceLimit(place.kind, number, place.point, place.limit)
                for place, number in self.numbered_places()
                if place.limit is not None
            ),
        )


class Place(models.Model):
    """Somewhere that matters to a person, such as their work."""

    class Kind(models.TextChoices):
        WORK = "work"
        SCHOOL = "school"
        FAMILY = "family"
        OTHER = "other"

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="places")
    kind = models.CharField(max_length=10, choices=Kind)
    address = models.CharField(max_length=200, blank=True)
    latitude = models.FloatField()
    longitude = models.FloatField()
    limit = models.PositiveSmallIntegerField(null=True, blank=True)  # whole kilometres

    class Meta:
        ordering = ["pk"]

    def __str__(self) -> str:
        return f"{self.person} / {self.kind}"

    @property
    def point(self) -> Point:
        return self.latitude, self.longitude
