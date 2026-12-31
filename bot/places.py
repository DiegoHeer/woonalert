"""The part of the chat about important places. Its texts are HTML, and a place can have any name."""

from html import escape

from django.db import transaction
from django.utils.translation import gettext as _
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from bot.render import PLACE_ICONS, place_name
from bot.screen import Screen, lines, rows
from people.addresses import AddressError, find, search
from people.models import MOST_PLACES, Person, Place

LIST = "places"
ADDRESS = "place:"  # with the kind of place behind it


def is_asking(person: Person) -> bool:
    return person.asking.startswith((LIST, ADDRESS))


def is_asking_address(person: Person) -> bool:
    return person.asking.startswith(ADDRESS)


def ask_again(person: Person) -> Screen:
    if is_asking_address(person):
        return ask_address(person, person.asking.removeprefix(ADDRESS))
    return list_places(person)


def list_places(person: Person, problem: str = "") -> Screen:
    _wait_at_the_list(person)
    places = person.numbered_places()
    buttons = [[_button(_title(place, number), f"place:{place.pk}")] for place, number in places]
    if len(places) < MOST_PLACES:
        kinds = [_button(f"{PLACE_ICONS[kind]} {place_name(kind, None)}", f"place_new:{kind}") for kind in Place.Kind]
        buttons += rows(kinds, 2)
    buttons.append([_button(_("Done") if places else _("Skip"), "places_done")])
    text = _("Which places are important to you? I show how far each home is, in a straight line.")
    return Screen(lines(problem, text), InlineKeyboardMarkup(buttons))


def ask_address(person: Person, kind: str, problem: str = "") -> Screen:
    if kind not in Place.Kind.values:
        return list_places(person)
    person.asking = ADDRESS + kind
    person.save(update_fields=["asking"])
    title = f"{PLACE_ICONS[kind]} <b>{place_name(kind, None)}</b>"
    text = _("Type the address or postcode. You can also send a location with 📎.")
    return Screen(lines(problem, f"{title}\n{text}"), InlineKeyboardMarkup([[_button(_("Back"), "places")]]))


def typed_address(person: Person, text: str) -> Screen:
    if not is_asking_address(person):
        return list_places(person)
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
    if not is_asking_address(person):
        return list_places(person, _("First tap what it is."))
    return _save(person, person.asking.removeprefix(ADDRESS), name, latitude, longitude)


def show_place(person: Person, pk: str) -> Screen:
    _wait_at_the_list(person)
    title = next((_title(place, number) for place, number in person.numbered_places() if place.pk == int(pk)), None)
    if not title:
        return list_places(person)
    buttons = [_button(_("Remove place"), f"place_remove:{pk}")]
    if person.places.count() < MOST_PLACES:
        buttons.append(_button(_("Add another"), LIST))
    buttons.append(_button(_("Done"), "places_done"))
    return Screen(escape(title), InlineKeyboardMarkup(rows(buttons, 2)))


def remove_place(person: Person, pk: str) -> Screen:
    person.places.filter(pk=pk).delete()
    return list_places(person)


@transaction.atomic
def _save(person: Person, kind: str, name: str, latitude: float, longitude: float) -> Screen:
    if kind not in Place.Kind.values:
        return list_places(person)
    same = {"kind": kind, "latitude": latitude, "longitude": longitude}  # a double tap must not add it twice
    place = person.places.filter(**same).first()
    if not place and person.places.count() >= MOST_PLACES:
        return list_places(person, _("You can save %(count)s places. Remove one first.") % {"count": MOST_PLACES})
    place = place or person.places.create(**same, address=name[:200])
    return show_place(person, str(place.pk))


def _wait_at_the_list(person: Person) -> None:
    person.asking = "" if person.setup_done else LIST
    person.save(update_fields=["asking"])


def _title(place: Place, number: int | None) -> str:
    return f"{PLACE_ICONS[place.kind]} {place_name(place.kind, number)}: {place.address or _('Location')}"


def _no_search() -> str:
    return _("I cannot search for addresses now. Send a location, or try again later.")


def _button(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text, callback_data=data)
