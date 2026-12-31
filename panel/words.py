from collections import defaultdict
from collections.abc import Iterable
from typing import Any

from django.utils import timezone
from django.utils.formats import date_format
from django.utils.text import get_text_list

from bot import render
from bot.render import describe, euros, place_name
from homes.models import Home, Match
from homes.rules import Note
from people.models import Person, Place
from sites.registry import READERS

MOST_TOWNS = 4


def site_name(code: str) -> str:
    return READERS[code].name if code in READERS else code


def short_site_name(code: str) -> str:
    return site_name(code).removeprefix("Woonnet ")


def sent_to(matches: Iterable[Match]) -> list[tuple[str, str]]:
    """The names of the people, for each moment that the home was sent."""
    names = defaultdict(list)
    for match in sorted((match for match in matches if match.sent_at), key=lambda match: match.sent_at):
        names[_sent(match)].append(match.person.name)
    return [(moment, _together(people)) for moment, people in names.items()]


def answers(matches: Iterable[Match]) -> str:
    names = defaultdict(list)
    for match in matches:
        names[match.answer].append(match.person.name)
    applied, refused = names[Match.Answer.APPLIED], names[Match.Answer.NOT_FOR_ME]
    sentences = [f"{_together(applied)} applied."] if applied else []
    return " ".join(sentences + ([f'{_together(refused)} said "Not for me".'] if refused else []))


def not_sent(home: Home) -> str:
    """What to say about the people who did not get this home."""
    waiting = [match.person.name for match in home.shown_matches if match.fits and not match.sent_at]
    if waiting:
        return f"Fits {_together(waiting)}" + (", but the home is gone." if home.gone else ". Not sent yet.")
    if any(match.sent_at for match in home.shown_matches):
        return ""
    if not home.shown_matches:
        return "Not judged for anybody."
    return "Fits nobody." if len(home.shown_matches) > 1 else f"Does not fit {home.shown_matches[0].person}."


def reasons(matches: Iterable[Match]) -> list[tuple[str, str]]:
    return _per_note((match.person.name, match.reasons) for match in matches if not _good(match))


def warnings(matches: Iterable[Match]) -> list[tuple[str, str]]:
    return _per_note((match.person.name, match.warnings) for match in matches if _good(match))


def why_not(matches: Iterable[Match]) -> str:
    return "Why not the others?" if any(_good(match) for match in matches) else "Why not?"


def state(person: Person) -> tuple[str, str]:
    """The kind of state, for the color, and its name."""
    if not person.chat_id:
        return "waits", "Not joined yet"
    if not person.setup_done:
        return "waits", "Setup not finished"
    if not person.active:
        return "paused", "Paused"
    return ("on", "Gets homes") if person.municipalities else ("wrong", "No towns chosen")


def looks_for(person: Person) -> str:
    """Never the income or the birth year: this is also shown in the list."""
    if not person.chat_id:
        return f"{person} did not open the invite link yet."
    if not person.setup_done:
        return f"{person} did not answer all questions yet."
    if not person.municipalities:
        return f"{person} gets nothing without a town."
    rent = "No highest rent" if person.max_rent is None else f"Up to {euros(person.max_rent)} a month"
    return f"{_towns(person.municipalities)}. {rent}, {_bedrooms(person.min_bedrooms)}, for {_household(person)}."


def distances(matches: Iterable[Match]) -> list[tuple[str, str]]:
    """How far the home is, for each person that it fits."""
    near = [(match.person.name, render.distances(match)) for match in matches if _good(match) and match.home.point]
    return [(name, text) for name, text in near if text]


def place_kinds(person: Person) -> str:
    """Never the address: this is shown in the list."""
    return _together([place_name(place.kind, number) for place, number in person.numbered_places()])


def places(person: Person) -> list[tuple[Place, str]]:
    return [(place, place_text(place, number)) for place, number in person.numbered_places()]


def place_text(place: Place, number: int | None) -> str:
    return f"{place_name(place.kind, number)}: {place.address or 'Location'}"


def _towns(towns: list[str]) -> str:
    if len(towns) > MOST_TOWNS:
        towns = [*towns[: MOST_TOWNS - 1], f"{len(towns) - MOST_TOWNS + 1} more towns"]
    return _together(towns)


def _bedrooms(fewest: int) -> str:
    return f"{fewest} bedroom{'s' if fewest > 1 else ''} or more" if fewest else "a studio is OK"


def _household(person: Person) -> str:
    people = "1 person" if person.people == 1 else f"{person.people} people"
    if not person.children:
        return people
    return f"{people}, {person.children} of them {'a child' if person.children == 1 else 'children'}"


def _good(match: Match) -> bool:
    return match.fits or match.sent_at is not None


def _per_note(notes_of: Iterable[tuple[str, list[dict[str, Any]]]]) -> list[tuple[str, str]]:
    """Each remark once, with the names of all people that it is about."""
    names = defaultdict(list)
    for name, notes in notes_of:
        for text in dict.fromkeys(describe(Note(**note)) for note in notes):
            names[text].append(name)
    return [(_together(people), text) for text, people in names.items()]


def _sent(match: Match) -> str:
    sent_at = timezone.localtime(match.sent_at)
    return "Sent " + date_format(sent_at, "H:i" if sent_at.date() == timezone.localdate() else "D j M H:i")


def _together(names: list[str]) -> str:
    return get_text_list(names, "and")
