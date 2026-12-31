from collections.abc import Callable, Iterable
from decimal import Decimal
from html import escape
from typing import Any

from django.db.models import prefetch_related_objects
from django.utils import timezone
from django.utils.formats import date_format, number_format
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy, gettext_noop, ngettext
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from homes.distance import kilometres
from homes.models import Home, Match
from homes.rules import Note
from people.models import Place
from sites.base import Allocation

MAX_MESSAGE = 4096
NOBODY_HAS_MORE = 99  # the sites write "no maximum" as 99 people
GROUPED = ("lower_chance", "priority_for")
CHANCES = {*GROUPED, "priority_unsure"}  # these say who goes first, not if you may react

ALLOCATIONS = {
    Allocation.WAITING_TIME: gettext_lazy("waiting time"),
    Allocation.LOTTERY: gettext_lazy("lottery"),
    Allocation.DIRECT_KANS: gettext_lazy("DirectKans (lottery, react before 20:15)"),
    Allocation.WISH_AND_WAIT: gettext_lazy("wish and wait"),
    Allocation.OUTSIDE_LANDLORD: gettext_lazy("outside landlord"),
    Allocation.FIRST_TO_RESPOND: gettext_lazy("first to respond"),
    Allocation.NEW_BUILD_PROJECT: gettext_lazy("new-build project"),
    Allocation.OTHER: gettext_lazy("other"),
}
PLACE_ICONS = {Place.Kind.WORK: "💼", Place.Kind.SCHOOL: "🎒", Place.Kind.FAMILY: "❤️", Place.Kind.OTHER: "📍"}
PLACE_NAMES = {
    Place.Kind.WORK: gettext_lazy("Work"),
    Place.Kind.SCHOOL: gettext_lazy("School"),
    Place.Kind.FAMILY: gettext_lazy("Family"),
    Place.Kind.OTHER: gettext_lazy("Other place"),
}
LIMITS = {
    "people": gettext_noop("household: %(range)s"),
    "children": gettext_noop("children under 18: %(range)s"),
    "income": gettext_noop("income: %(range)s a year"),
    "age": gettext_noop("age: %(range)s"),
}
TEXTS = {
    "closed": gettext_noop("The closing date has passed."),
    "place": gettext_noop("%(place)s is not one of the chosen towns."),
    "rent": gettext_noop("The rent of %(rent)s is above the maximum of %(max)s."),
    "bedrooms": gettext_noop("Too few bedrooms: %(bedrooms)s."),
    "large_family": gettext_noop("Only for large families: %(min)s people or more."),
    "too_far": gettext_noop("%(place)s is %(distance)s km away. The limit is %(limit)s km."),
    "unknown_distance": gettext_noop("I do not know how far this home is from your places."),
    "unknown_place": gettext_noop("I do not know which municipality %(place)s is in."),
    "unknown_rent": gettext_noop("The site does not give the basic rent."),
    "unknown_bedrooms": gettext_noop("The site does not give the number of bedrooms."),
    "unknown_group": gettext_noop("Meant for a special group: %(group)s."),
    "unknown_condition": gettext_noop("Check this condition: %(text)s."),
    "income_not_set": gettext_noop("There is an income limit, and your income is not set."),
    "age_not_set": gettext_noop("There is an age limit, and your birth year is not set."),
    "age_unsure": gettext_noop("You are close to the age limit. Check it on the site."),
    "special_case": gettext_noop("A special rule applies. Check if it is for you."),
    "lower_chance": gettext_noop("Lower chance. These people go first: %(who)s"),
    "priority_for": gettext_noop("Priority for: %(who)s"),
}
UNSURE_PRIORITIES = {
    "income_not_set": gettext_noop("Other people may go first. That depends on your income, which is not set."),
    "age_not_set": gettext_noop("Other people may go first. That depends on your birth year, which is not set."),
    "age_unsure": gettext_noop("Other people may go first. You are close to the age limit."),
    "special_case": gettext_noop("Other people may go first. A special rule applies."),
}


def describe(note: Note) -> str:
    """One note in plain words, in the active language."""
    if note.code in LIMITS:
        return _(LIMITS[note.code]) % {"range": _range(note.code, note.values["min"], note.values["max"])}
    if note.code == "priority_unsure":
        return _(UNSURE_PRIORITIES[note.values["what"]])
    if note.code in GROUPED:
        return _(TEXTS[note.code]) % {"who": _who(note)}
    if note.code == "too_far":
        place = place_name(note.values["kind"], note.values["number"])
        distance = number_format(note.values["distance"], decimal_pos=1)
        return _(TEXTS[note.code]) % {"place": place, "distance": distance, "limit": note.values["limit"]}
    values = {name: euros(value) if note.code == "rent" else value for name, value in note.values.items()}
    return _(TEXTS[note.code]) % values


def home_message(match: Match) -> tuple[str, InlineKeyboardMarkup]:
    home = match.home
    town = f" ({escape(home.municipality)})" if home.municipality not in (None, home.place) else ""
    lines = [f"🏠 <b>{escape(str(home))}</b>{town}", facts(home)]
    if line := distances(match):
        lines.append(line)
    if home.closes_at:
        closes = date_format(timezone.localtime(home.closes_at), "D j M H:i")
        lines.append("⏰ " + _("React before %(moment)s") % {"moment": closes})
    lines += _note_lines([Note(**note) for note in match.warnings])
    return "\n".join(lines), home_buttons(match)


def home_buttons(match: Match) -> InlineKeyboardMarkup:
    def button(answer: Match.Answer, text: str) -> InlineKeyboardButton:
        chosen = "✅ " if match.answer == answer else ""
        return InlineKeyboardButton(chosen + text, callback_data=f"answer:{match.pk}:{answer}")

    answers = [button(Match.Answer.APPLIED, _("I applied")), button(Match.Answer.NOT_FOR_ME, _("Not for me"))]
    return InlineKeyboardMarkup([[InlineKeyboardButton(_("Open home"), url=match.home.url)], answers])


def list_messages(matches: Iterable[Match], title: str) -> list[tuple[str, list[Match]]]:
    """Put many homes in as few messages as Telegram allows."""
    messages: list[tuple[str, list[Match]]] = []
    matches = list(matches)
    prefetch_related_objects(matches, "person__places")
    for match in matches:
        line = _list_line(match)
        if not messages or len(messages[-1][0]) + len(line) + 2 > MAX_MESSAGE:
            messages.append((f"<b>{escape(title)}</b>", []))
        text, shown = messages[-1]
        messages[-1] = (f"{text}\n\n{line}", [*shown, match])
    return messages


def euros(value: Decimal | int | str) -> str:
    amount = Decimal(value)
    number = number_format(amount, decimal_pos=0 if amount == int(amount) else 2, force_grouping=True)
    return _("€%(amount)s") % {"amount": number}


def place_name(kind: str, number: int | None) -> str:
    return f"{PLACE_NAMES[kind]} {number}" if number else str(PLACE_NAMES[kind])


def distances(match: Match) -> str:
    """How far the home is from each place of the person. Empty without places."""
    places, home = match.person.numbered_places(), match.home.point
    if places and home is None:
        return "📍 " + _("Distance unknown")
    return " · ".join(
        f"{PLACE_ICONS[place.kind]} {place_name(place.kind, number)} {_kilometres(kilometres(place.point, home))}"
        for place, number in places
    )


def _kilometres(distance: float) -> str:
    decimals = 1 if round(distance, 1) < 10 else 0
    return _("%(distance)s km") % {"distance": number_format(round(distance, decimals), decimal_pos=decimals)}


def _list_line(match: Match) -> str:
    codes = {note["code"] for note in match.warnings}
    chance = " · " + _("lower chance") if "lower_chance" in codes else ""
    check = " ⚠️" if codes - CHANCES else ""
    title = f'🏠 <a href="{escape(match.home.url)}">{escape(str(match.home))}</a>'
    return "\n".join(filter(None, [title, facts(match.home) + chance + check, distances(match)]))


def facts(home: Home) -> str:
    rent = _("%(rent)s basic rent") % {"rent": euros(home.rent)} if home.rent else _("rent unknown")
    return " · ".join([rent, _bedrooms(home.bedrooms), str(ALLOCATIONS[Allocation(home.allocation)])])


def _bedrooms(count: int | None) -> str:
    if count is None:
        return _("bedrooms unknown")
    return ngettext("%(count)s bedroom", "%(count)s bedrooms", count) % {"count": count} if count else _("studio")


def _note_lines(notes: list[Note]) -> list[str]:
    checks = [f"⚠️ {escape(describe(note))}" for note in notes if note.code not in CHANCES]
    chances = [f"ℹ️ {escape(describe(note))}" for note in notes if note.code == "priority_unsure"]
    for code in GROUPED:
        if who := dict.fromkeys(_who(note) for note in notes if note.code == code):
            chances.append("ℹ️ " + escape(_(TEXTS[code]) % {"who": "; ".join(who)}))
    return (checks or ["✅ " + _("Fits your settings")]) + chances


def _who(note: Note) -> str:
    if note.code == "priority_for":
        return note.values["text"].removeprefix("Voorrang voor ")
    what = note.values["what"]
    return describe(Note(what, {"min": note.values["min"], "max": note.values["max"]}))


def _range(what: str, low: int | None, high: int | None) -> str:
    show: Callable[[Any], str] = euros if what == "income" else str
    if what == "people" and high == NOBODY_HAS_MORE:
        high = None
    if low == high and low is not None:
        return show(low)
    if low and high is not None:
        return _("%(low)s to %(high)s") % {"low": show(low), "high": show(high)}
    if high is not None:
        return _("up to %(high)s") % {"high": show(high)}
    return _("%(low)s or more") % {"low": show(low or 0)}
