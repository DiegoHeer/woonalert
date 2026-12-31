import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from django.utils.functional import Promise
from django.utils.translation import activate, gettext_lazy, override
from django.utils.translation import gettext as _
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from bot.places import ask_again, is_asking, list_places, place_title
from bot.render import euros
from bot.screen import Screen, lines, rows
from homes.checking import save_and_judge
from people.models import Person, Place
from sites.registry import READERS

NUMBER = re.compile(r"€?\s*(\d{1,3}(?:[., ]\d{3})+|\d+)(?:[.,](\d\d|-))?")
SKIP = ""

Choices = list[tuple[str, str]]


@dataclass(frozen=True)
class Question:
    label: Promise
    text: Promise
    choices: Callable[[Person], Choices] = lambda person: []
    typed: range = range(0)
    skip: Promise | None = None
    only_later: bool = False


QUESTIONS = {
    "language": Question(
        label=gettext_lazy("Language"),
        text=gettext_lazy("Which language do you want? / Welke taal wil je?"),
        choices=lambda person: Person.Language.choices,
    ),
    "municipalities": Question(
        label=gettext_lazy("Towns"),
        text=gettext_lazy("In which municipalities do you want to live? Tap all that are OK."),
    ),
    "max_rent": Question(
        label=gettext_lazy("Highest rent"),
        text=gettext_lazy("What is the highest basic rent you want to pay each month? Tap an amount or type one."),
        choices=lambda person: [(str(rent), _("up to %(rent)s") % {"rent": euros(rent)}) for rent in (741, 960, 1264)],
        typed=range(200, 5001),
        skip=gettext_lazy("No maximum"),
    ),
    "min_bedrooms": Question(
        label=gettext_lazy("Fewest bedrooms"),
        text=gettext_lazy("How many bedrooms do you need at least?"),
        choices=lambda person: [("0", _("Studio is OK")), *_numbers(range(1, 5))],
    ),
    "people": Question(
        label=gettext_lazy("People"),
        text=gettext_lazy("How many people will live in the home, you included?"),
        choices=lambda person: _numbers(range(1, 9)),
    ),
    "children": Question(
        label=gettext_lazy("Children under 18"),
        text=gettext_lazy("How many of them are children under 18?"),
        choices=lambda person: _numbers(range(person.people)),
    ),
    "income": Question(
        label=gettext_lazy("Income"),
        text=gettext_lazy(
            "What is your gross income per year, together with your partner? Type a number, for example 35000."
            " Per month? Multiply it by 12 and add holiday pay."
        ),
        typed=range(5_000, 1_000_000),
        skip=gettext_lazy("Skip"),
    ),
    "birth_year": Question(
        label=gettext_lazy("Birth year"),
        text=gettext_lazy("In which year were you born? Type it, for example 1990. Some homes have an age limit."),
        typed=range(1920, 2015),
        skip=gettext_lazy("Skip"),
    ),
    "directkans_reminder": Question(
        label=gettext_lazy("DirectKans reminder"),
        text=gettext_lazy("Do you want a reminder at 19:55 every day? DirectKans homes appear at 20:00."),
        choices=lambda person: [("1", _("Yes")), ("0", _("No"))],
        only_later=True,
    ),
}


def ask(person: Person, field: str, problem: str = "") -> Screen:
    _save(person, asking=field)
    if field == "municipalities":
        return _towns_screen(person, problem)
    question = QUESTIONS[field]
    choices = question.choices(person)
    if question.skip:
        choices = [*choices, (SKIP, str(question.skip))]
    buttons = [InlineKeyboardButton(text, callback_data=f"set:{field}:{value}") for value, text in choices]
    return Screen(lines(problem, str(question.text)), InlineKeyboardMarkup(rows(buttons, 2)))


def answer(person: Person, field: str, raw: str) -> Screen:
    question = QUESTIONS.get(field)
    if not question or field == "municipalities":
        return settings_screen(person)
    value = _read(question, person, raw)
    if value is None and not (raw == SKIP and question.skip):
        return ask(person, field, _("I do not understand that answer."))
    values = {field: value}
    if field == "language":
        activate(value)
    if field == "people" and person.children >= value:
        values["children"] = value - 1
    return _next(person, field, **values)


def toggle_town(person: Person, town: str) -> Screen:
    return _toggle(person, {town} & {name for reader in READERS.values() for name in reader.municipalities})


def toggle_site(person: Person, code: str) -> Screen:
    return _toggle(person, set(READERS[code].municipalities) if code in READERS else set())


def finish_towns(person: Person) -> Screen:
    if not person.municipalities:
        return ask(person, "municipalities", _("Choose at least one town."))
    return _next(person, "municipalities")


def finish_places(person: Person) -> Screen:
    if person.setup_done or not is_asking(person):
        return settings_screen(person)
    if not person.municipalities:
        return ask(person, "municipalities", _("Choose at least one town."))
    save_and_judge(person, setup_done=True, active=True, asking="")
    done = _("Done! 🎉 I send you a message when a home fits you. Homes that are online now come first.")
    return Screen(lines(done, _("Change your settings with /settings."), _admin_note()))


def settings_screen(person: Person) -> Screen:
    if not person.setup_done:
        return ask_again(person) if is_asking(person) else ask(person, person.asking or "language")
    _save(person, asking="")
    buttons = [
        InlineKeyboardButton(f"{question.label}: {_current(person, field)}", callback_data=f"ask:{field}")
        for field, question in QUESTIONS.items()
    ]
    places = _("Important places")
    buttons.append(InlineKeyboardButton(f"{places}: {person.places.count()}", callback_data="places"))
    text = _("These are your settings. Tap one to change it.")
    return Screen(lines(text, _admin_note()), InlineKeyboardMarkup(rows(buttons, 1)))


def changes_text(person: Person, fields: Iterable[str]) -> str:
    """Tell a person, in their own language, what the admin changed."""
    with override(person.language):
        lines = [_("The admin of this bot changed your settings.")]
        for field in fields:
            if field == "active":
                lines.append(_("Messages: on") if person.active else _("Messages: paused"))
            else:
                towns = ", ".join(person.municipalities) if field == "municipalities" else ""
                lines.append(f"{QUESTIONS[field].label}: {towns or _current(person, field)}")
        return "\n".join(lines)


def place_removed_text(person: Person, place: Place, number: int | None) -> str:
    with override(person.language):
        removed = _("Place removed: %(place)s") % {"place": place_title(place, number)}
        return "\n".join([_("The admin of this bot changed your settings."), removed])


def _next(person: Person, field: str, **values: object) -> Screen:
    if person.setup_done:
        save_and_judge(person, **values)
        return settings_screen(person)
    _save(person, **values)
    order = [name for name, question in QUESTIONS.items() if not question.only_later]
    if person.people == 1:
        order.remove("children")
    following = order[order.index(field) + 1 :] if field in order else order
    return ask(person, following[0]) if following else list_places(person)


def _toggle(person: Person, towns: set[str]) -> Screen:
    chosen = set(person.municipalities)
    chosen = chosen - towns if towns <= chosen else chosen | towns
    save_and_judge(person, municipalities=sorted(chosen))
    return ask(person, "municipalities", "" if chosen else _("Choose at least one town."))


def _towns_screen(person: Person, problem: str) -> Screen:
    buttons = []
    for reader in READERS.values():
        everything = _("All of %(site)s") % {"site": reader.name}
        buttons.append([_town_button(person, everything, f"towns:{reader.code}", reader.municipalities)])
        buttons += rows([_town_button(person, town, f"town:{town}", [town]) for town in reader.municipalities], 2)
    buttons.append([InlineKeyboardButton(_("Done"), callback_data="towns_done")])
    return Screen(lines(problem, str(QUESTIONS["municipalities"].text)), InlineKeyboardMarkup(buttons))


def _town_button(person: Person, text: str, data: str, towns: Iterable[str]) -> InlineKeyboardButton:
    mark = "✅" if set(towns) <= set(person.municipalities) else "▫️"
    return InlineKeyboardButton(f"{mark} {text}", callback_data=data)


def _read(question: Question, person: Person, raw: str) -> str | int | None:
    if raw in dict(question.choices(person)):
        return int(raw) if raw.isdigit() else raw
    if found := NUMBER.fullmatch(raw.strip()):
        has_cents = found[2] not in (None, "-", "00")
        number = int(re.sub(r"\D", "", found[1])) + has_cents
        return number if number in question.typed else None
    return None


def _current(person: Person, field: str) -> str:
    value = getattr(person, field)
    if field == "municipalities":
        return str(len(value))
    if value is None:
        return "–"
    if field in ("income", "max_rent"):
        return euros(value)
    return dict(QUESTIONS[field].choices(person)).get(str(int(value)) if field != "language" else value, str(value))


def _admin_note() -> str:
    return _("The admin of this bot can see and change these settings.")


def _numbers(numbers: range) -> Choices:
    return [(str(number), str(number)) for number in numbers]


def _save(person: Person, **values: object) -> None:
    for name, value in values.items():
        setattr(person, name, value)
    person.save(update_fields=list(values))
