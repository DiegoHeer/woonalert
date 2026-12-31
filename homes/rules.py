from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import Enum, auto
from math import ceil
from typing import Any

from django.utils import timezone

from homes.conditions import read_condition
from homes.distance import Point, kilometres
from sites.base import HomeData, Rule

LARGE_FAMILY = 5


class Outcome(Enum):
    PASS = auto()
    FAIL = auto()
    UNKNOWN = auto()


@dataclass(frozen=True)
class PlaceLimit:
    """How many kilometres a home may be from a place of the person."""

    kind: str
    number: int | None
    point: Point
    limit: int


@dataclass(frozen=True)
class Preferences:
    municipalities: frozenset[str]
    max_rent: Decimal | None
    min_bedrooms: int
    income: int | None
    people: int
    children: int
    birth_year: int | None
    places: tuple[PlaceLimit, ...] = ()


@dataclass(frozen=True)
class Note:
    """Why a home is hidden or unsure, as a code that each language can put into words."""

    code: str
    values: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Answer:
    outcome: Outcome
    notes: tuple[Note, ...] = ()


@dataclass(frozen=True)
class Verdict:
    fits: bool
    reasons: list[Note]
    warnings: list[Note]


# What can be true for a person: no value when unknown, two ages when the birthday is unknown.
Facts = dict[str, tuple[int, ...]]

PASS = Answer(Outcome.PASS)


def judge(home: HomeData, person: Preferences, now: datetime) -> Verdict:
    facts = facts_about(person, now)
    answers = [
        _still_open(home, now),
        _place(home, person),
        _rent(home, person),
        _bedrooms(home, person),
        _groups(home, person),
        _places(home, person),
        evaluate({"min_age": home.min_age, "max_age": home.max_age}, facts),
        evaluate(home.requirements, facts),
    ]
    reasons = _notes(answers, Outcome.FAIL)
    warnings = _notes(answers, Outcome.UNKNOWN) + _priority_notes(home.priorities, facts)
    return Verdict(fits=not reasons, reasons=reasons, warnings=_unique(warnings))


def facts_about(person: Preferences, now: datetime) -> Facts:
    turns = timezone.localtime(now).year - person.birth_year if person.birth_year else None
    return {
        "people": (person.people,),
        "children": (person.children,),
        "income": () if person.income is None else (person.income,),
        "age": () if turns is None else (turns - 1, turns),
    }


def evaluate(rule: Rule | None, facts: Facts) -> Answer:
    if not rule:
        return PASS
    answers = [evaluate(part, facts) for part in rule.get("and", [])]
    if rule.get("or"):
        answers.append(_any([evaluate(part, facts) for part in rule["or"]]))
    answers.append(_limits(rule, facts))
    return _all(answers)


def _limits(rule: Rule, facts: Facts) -> Answer:
    limits = read_condition(rule["name"]) if "name" in rule else rule
    if limits is None:
        return Answer(Outcome.UNKNOWN, (Note("unknown_condition", {"text": rule["name"]}),))
    answer = _all([_within(what, limits, possible) for what, possible in facts.items()])
    if answer.outcome is Outcome.PASS and limits.get("exception"):
        return Answer(Outcome.UNKNOWN, (Note("special_case"),))
    return answer


def _within(what: str, limits: Rule, possible: tuple[int, ...]) -> Answer:
    low, high = limits.get(f"min_{what}"), limits.get(f"max_{what}")
    if low is None and high is None:
        return PASS
    if not possible:
        return Answer(Outcome.UNKNOWN, (Note(f"{what}_not_set"),))
    fitting = [value for value in possible if (low is None or value >= low) and (high is None or value <= high)]
    if len(fitting) == len(possible):
        return PASS
    values = {"min": low, "max": high}
    if fitting:
        return Answer(Outcome.UNKNOWN, (Note(f"{what}_unsure", values),))
    return Answer(Outcome.FAIL, (Note(what, values),))


def _all(answers: Iterable[Answer]) -> Answer:
    answers = list(answers)
    for outcome in (Outcome.FAIL, Outcome.UNKNOWN):
        if notes := _notes(answers, outcome):
            return Answer(outcome, tuple(notes))
    return PASS


def _any(answers: list[Answer]) -> Answer:
    for outcome in (Outcome.PASS, Outcome.UNKNOWN, Outcome.FAIL):
        if options := [answer for answer in answers if answer.outcome is outcome]:
            return min(options, key=_distance)
    return PASS


def _distance(answer: Answer) -> tuple[bool, int]:
    """The option for the right household size, with the fewest problems, explains the most."""
    return any(note.code == "people" for note in answer.notes), len(answer.notes)


def _priority_notes(priorities: Rule | None, facts: Facts) -> list[Note]:
    if not priorities:
        return []
    answers = [evaluate(part, facts) for part in priorities.get("and", [priorities])]
    behind = [Note("lower_chance", {"what": note.code, **note.values}) for note in _notes(answers, Outcome.FAIL)]
    unsure = [
        Note("priority_for", note.values)
        if note.code == "unknown_condition"
        else Note("priority_unsure", {"what": note.code, **note.values})
        for note in _notes(answers, Outcome.UNKNOWN)
    ]
    return behind + unsure


def _still_open(home: HomeData, now: datetime) -> Answer:
    closed = home.closes_at is not None and home.closes_at < now
    return Answer(Outcome.FAIL, (Note("closed"),)) if closed else PASS


def _place(home: HomeData, person: Preferences) -> Answer:
    if home.municipality is None:
        return Answer(Outcome.UNKNOWN, (Note("unknown_place", {"place": home.place}),))
    if home.municipality not in person.municipalities:
        return Answer(Outcome.FAIL, (Note("place", {"place": home.municipality}),))
    return PASS


def _rent(home: HomeData, person: Preferences) -> Answer:
    if home.rent is None:
        return Answer(Outcome.UNKNOWN, (Note("unknown_rent"),))
    if person.max_rent is not None and home.rent > person.max_rent:
        return Answer(Outcome.FAIL, (Note("rent", {"rent": str(home.rent), "max": str(person.max_rent)}),))
    return PASS


def _bedrooms(home: HomeData, person: Preferences) -> Answer:
    if home.bedrooms is None:
        return Answer(Outcome.UNKNOWN, (Note("unknown_bedrooms"),))
    if home.bedrooms < person.min_bedrooms:
        return Answer(Outcome.FAIL, (Note("bedrooms", {"bedrooms": home.bedrooms, "min": person.min_bedrooms}),))
    return PASS


def _groups(home: HomeData, person: Preferences) -> Answer:
    if home.large_family and person.people < LARGE_FAMILY:
        return Answer(Outcome.FAIL, (Note("large_family", {"min": LARGE_FAMILY}),))
    unknown = tuple(Note("unknown_group", {"group": group}) for group in home.other_groups)
    return Answer(Outcome.UNKNOWN, unknown) if unknown else PASS


def _places(home: HomeData, person: Preferences) -> Answer:
    if not person.places:
        return PASS
    if home.latitude is None or home.longitude is None:
        return Answer(Outcome.UNKNOWN, (Note("unknown_distance"),))
    point = home.latitude, home.longitude
    return _all(_place_limit(place, kilometres(place.point, point)) for place in person.places)


def _place_limit(place: PlaceLimit, distance: float) -> Answer:
    if distance <= place.limit:
        return PASS
    shown = ceil(distance * 10) / 10  # rounded up, else 10.04 km reads as inside a limit of 10 km
    values = {"kind": place.kind, "number": place.number, "distance": shown, "limit": place.limit}
    return Answer(Outcome.FAIL, (Note("too_far", values),))


def _notes(answers: Iterable[Answer], outcome: Outcome) -> list[Note]:
    return _unique(note for answer in answers if answer.outcome is outcome for note in answer.notes)


def _unique(notes: Iterable[Note]) -> list[Note]:
    unique: list[Note] = []
    for note in notes:
        if note not in unique:
            unique.append(note)
    return unique
