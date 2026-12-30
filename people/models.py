from django.db import models

from homes.rules import Preferences


class PersonQuerySet(models.QuerySet):
    def ready(self) -> PersonQuerySet:
        return self.filter(active=True, chat_id__isnull=False).exclude(municipalities=[])


class Person(models.Model):
    class Language(models.TextChoices):
        ENGLISH = "en", "English"
        DUTCH = "nl", "Nederlands"

    name = models.CharField(max_length=100)
    invite_token = models.CharField(max_length=64, unique=True, null=True, blank=True, editable=False)
    chat_id = models.BigIntegerField(unique=True, null=True, blank=True, editable=False)
    language = models.CharField(max_length=2, choices=Language, default=Language.ENGLISH)
    active = models.BooleanField(default=True)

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

    def preferences(self) -> Preferences:
        return Preferences(
            municipalities=frozenset(self.municipalities),
            max_rent=self.max_rent,
            min_bedrooms=self.min_bedrooms,
            income=self.income,
            people=self.people,
            children=self.children,
            birth_year=self.birth_year,
        )
