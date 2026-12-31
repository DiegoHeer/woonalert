"""The part of the chat about important places. Its texts are HTML, and a place can have any name."""

import re
from html import escape

from django.utils.translation import gettext as _
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from bot.render import PLACE_ICONS, place_name
from bot.screen import Screen, lines, rows
from homes.checking import judging_after
from people.addresses import AddressError, find, search
from people.models import MOST_PLACES, Person, Place

LIST = "places"
ADDRESS = "place:"  # with the kind of place behind it
LIMIT = "limit:"  # with the number of the place behind it
LIMITS = range(1, 101)
KILOMETRES = re.compile(r"([0-9]+)\s*(?:km)?", re.IGNORECASE)


def is_asking(person: Person) -> bool:
    return person.asking.startswith((LIST, ADDRESS, LIMIT))


def is_asking_address(person: Person) -> bool:
    return person.asking.startswith(ADDRESS)


def ask_again(person: Person) -> Screen:
    if is_asking_address(person):
        return ask_address(person, person.asking.removeprefix(ADDRESS))
    if person.asking.startswith(LIMIT):
        return ask_limit(person, person.asking.removeprefix(LIMIT))
    return list_places(person)


def typed(person: Person, text: str) -> Screen:
    if is_asking_address(person):
        return _search_address(person, text)
    if person.asking.startswith(LIMIT):
        return set_limit(person, person.asking.removeprefix(LIMIT), text)
    return list_places(person)


def list_places(person: Person, problem: str = "") -> Screen:
    _wait_at_the_list(person)
    places = person.numbered_places()
    buttons = [[_button(place_title(place, number), f"place:{place.pk}")] for place, number in places]
    if len(places) < MOST_PLACES:
        kinds = [_button(f"{PLACE_ICONS[kind]} {place_name(kind, None)}", f"place_new:{kind}") for kind in Place.Kind]
        buttons += rows(kinds, 2)
    buttons.append([_button(_("Done") if places else _("Skip"), "places_done")])
    text = _("Which places are important to you? I show how far each home is, in a straight line.")
    return Screen(lines(problem, text), InlineKeyboardMarkup(buttons))


def ask_address(person: Person, kind: str, problem: str = "") -> Screen:
    if kind not in Place.Kind.values:
        return list_places(person)
    _ask(person, ADDRESS + kind)
    title = f"{PLACE_ICONS[kind]} <b>{place_name(kind, None)}</b>"
    text = _("Type the address or postcode. You can also send a location with 📎.")
    return Screen(lines(problem, f"{title}\n{text}"), InlineKeyboardMarkup([[_button(_("Back"), "places")]]))


def _search_address(person: Person, text: str) -> Screen:
    kind = person.asking.removeprefix(ADDRESS)
    try:
        found = search(text)
    except AddressError:
        return ask_address(person, kind, _no_search())
    if not found:
        return ask_address(person, kind, _("I did not find that address."))
    buttons = [_button(address.name, f"place_pick:{kind}:{address.id}") for address in found]
    buttons.append(_button(_("Try again"), f"place_new:{kind}"))
    return Screen(_("Which one is right?"), InlineKeyboardMarkup(rows(buttons, 1)))


def pick_address(person: Person, kind: str, id: str) -> Screen:
    try:
        address = find(id)
    except AddressError:
        return ask_address(person, kind, _no_search())
    if not address:
        return ask_address(person, kind, _("I did not find that address."))
    return _save(person, kind, address.name, address.latitude, address.longitude)


def save_location(person: Person, latitude: float, longitude: float, name: str) -> Screen:
    if person.asking.startswith(LIMIT):
        return ask_limit(person, person.asking.removeprefix(LIMIT), _which_limits())
    if not is_asking_address(person):
        return list_places(person, _("First tap what it is."))
    return _save(person, person.asking.removeprefix(ADDRESS), name, latitude, longitude)


def show_place(person: Person, pk: str) -> Screen:
    _wait_at_the_list(person)
    found = _find(person, pk)
    if not found:
        return list_places(person)
    place, title = found
    if place.limit is None:
        limit, change = _("Homes too far away: always show"), _("Hide homes that are too far")
    else:
        limit = _("Homes further than %(limit)s km: hidden") % {"limit": place.limit}
        change = _("Change the limit")
    buttons = [_button(change, f"place_far:{pk}"), _button(_("Remove place"), f"place_remove:{pk}")]
    if person.places.count() < MOST_PLACES:
        buttons.append(_button(_("Add another"), LIST))
    buttons.append(_button(_("Done"), "places_done"))
    return Screen(f"{escape(title)}\n{limit}", InlineKeyboardMarkup(rows(buttons, 1)))


def ask_limit(person: Person, pk: str, problem: str = "") -> Screen:
    found = _find(person, pk)
    if not found:
        return list_places(person)
    _ask(person, LIMIT + pk)
    buttons = [_button(_("%(distance)s km") % {"distance": km}, f"place_limit:{pk}:{km}") for km in (5, 10, 20)]
    buttons.append(_button(_("Always show"), f"place_limit:{pk}:"))
    text = _(
        "How many kilometres away is still OK? This is a straight line, so the trip is longer. Tap or type a number."
    )
    keyboard = [*rows(buttons, 3), [_button(_("Back"), f"place:{pk}")]]
    return Screen(lines(problem, escape(found[1]), text), InlineKeyboardMarkup(keyboard))


def set_limit(person: Person, pk: str, raw: str) -> Screen:
    typed_number = KILOMETRES.fullmatch(raw.strip())
    limit = int(typed_number[1]) if typed_number else None
    if raw and limit not in LIMITS:
        return ask_limit(person, pk, _which_limits())
    with judging_after(person):
        person.places.filter(pk=pk).update(limit=limit)
    return show_place(person, pk)


def remove_place(person: Person, pk: str) -> Screen:
    with judging_after(person):
        person.places.filter(pk=pk).delete()
    return list_places(person)


def _save(person: Person, kind: str, name: str, latitude: float, longitude: float) -> Screen:
    if kind not in Place.Kind.values:
        return list_places(person)
    same = {"kind": kind, "latitude": latitude, "longitude": longitude}  # a double tap must not add it twice
    with judging_after(person):
        place = person.places.filter(**same).first()
        if not place and person.places.count() < MOST_PLACES:
            place = person.places.create(**same, address=name[:200])
    if not place:
        return list_places(person, _("You can save %(count)s places. Remove one first.") % {"count": MOST_PLACES})
    return show_place(person, str(place.pk))


def _wait_at_the_list(person: Person) -> None:
    _ask(person, "" if person.setup_done else LIST)


def _ask(person: Person, what: str) -> None:
    person.asking = what
    person.save(update_fields=["asking"])


def _find(person: Person, pk: str) -> tuple[Place, str] | None:
    """The place and its title, only when it belongs to this person."""
    return next(
        ((place, place_title(place, number)) for place, number in person.numbered_places() if place.pk == int(pk)), None
    )


def place_title(place: Place, number: int | None) -> str:
    return f"{PLACE_ICONS[place.kind]} {place_name(place.kind, number)}: {place.address or _('Location')}"


def _which_limits() -> str:
    return _("Choose a whole number from 1 to 100.")


def _no_search() -> str:
    return _("I cannot search for addresses now. Send a location, or try again later.")


def _button(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text, callback_data=data)
