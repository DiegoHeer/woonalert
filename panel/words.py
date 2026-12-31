from collections import defaultdict
from collections.abc import Iterable
from typing import Any

from django.utils import timezone
from django.utils.formats import date_format
from django.utils.text import get_text_list

from bot.render import describe, euros
from homes.models import Match
from homes.rules import Note
from people.models import Person
from sites.registry import READERS

MOST_TOWNS = 4


def site_name(code: str) -> str:
    return READERS[code].name if code in READERS else code


def short_site_name(code: str) -> str:
    return site_name(code).removeprefix("Woonnet ")


def in_words(notes: list[dict[str, Any]]) -> str:
    return " · ".join(describe(Note(**note)) for note in notes)


def result(match: Match) -> str:
    if match.sent_at:
        return _sent(match)
    if match.fits:
        return "Not sent: the home is gone" if match.home.gone else "Not sent yet"
    return "Hidden: " + in_words(match.reasons)


def sent_to(matches: Iterable[Match]) -> list[tuple[str, str]]:
    """The names of the people, for each moment that the home was sent."""
    names = defaultdict(list)
    for match in sorted(matches, key=lambda match: match.sent_at):
        names[_sent(match)].append(match.person.name)
    return [(moment, _together(people)) for moment, people in names.items()]


def answers(matches: Iterable[Match]) -> str:
    names = defaultdict(list)
    for match in matches:
        names[match.answer].append(match.person.name)
    applied, refused = names[Match.Answer.APPLIED], names[Match.Answer.NOT_FOR_ME]
    sentences = [f"{_together(applied)} applied."] if applied else []
    return " ".join(sentences + ([f'{_together(refused)} said "Not for me".'] if refused else []))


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


def _sent(match: Match) -> str:
    sent_at = timezone.localtime(match.sent_at)
    return "Sent " + date_format(sent_at, "H:i" if sent_at.date() == timezone.localdate() else "D j M H:i")


def _together(names: list[str]) -> str:
    return get_text_list(names, "and")
