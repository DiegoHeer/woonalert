from collections import defaultdict
from collections.abc import Iterable
from typing import Any

from django.utils import timezone
from django.utils.formats import date_format
from django.utils.text import get_text_list

from bot.render import describe
from homes.models import Match
from homes.rules import Note
from sites.registry import READERS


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


def _sent(match: Match) -> str:
    sent_at = timezone.localtime(match.sent_at)
    return "Sent " + date_format(sent_at, "H:i" if sent_at.date() == timezone.localdate() else "D j M H:i")


def _together(names: list[str]) -> str:
    return get_text_list(names, "and")
