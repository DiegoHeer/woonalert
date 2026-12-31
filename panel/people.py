"""The pages about people."""

from copy import copy
from datetime import timedelta

from django.contrib import messages
from django.core.exceptions import ImproperlyConfigured
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from bot.notify import send_text
from bot.setup import QUESTIONS, changes_text, place_removed_text
from homes.checking import judging_after, save_and_judge
from homes.overview import midnight, sent_since
from panel.forms import NewPersonForm, PersonForm
from panel.words import place_text
from people.models import Person

NEW_LINK = "new_link"


def people(request: HttpRequest) -> HttpResponse:
    counts = _sent_this_week()
    rows = [
        (person, counts.get(person.pk, 0))
        for person in Person.objects.order_by("name", "pk").prefetch_related("places")
    ]
    return render(request, "panel/people.html", {"page": "people", "rows": rows})


def new_person(request: HttpRequest) -> HttpResponse:
    form = NewPersonForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        return _show_new_link(request, form.save())
    return render(request, "panel/new_person.html", {"page": "people", "form": form})


def person(request: HttpRequest, pk: int) -> HttpResponse:
    person = get_object_or_404(Person, pk=pk)
    form = PersonForm(request.POST if request.method == "POST" else None, instance=copy(person))
    if form.is_valid():
        _save(request, person, form)
        return redirect("person", pk)
    shown = {
        "page": "people",
        "person": person,
        "form": form,
        "sent": _sent_this_week().get(pk, 0),
        "link": _new_link_once(request, pk),
    }
    return render(request, "panel/person.html", shown)


def set_active(request: HttpRequest, pk: int) -> HttpResponse:
    person, active = get_object_or_404(Person, pk=pk), request.POST.get("active") == "1"
    if "active" in request.POST and person.setup_done and person.active != active:
        _tell_and_save(request, person, active=active)
        messages.success(request, _after(person))
    return redirect("person", pk)


def invite(request: HttpRequest, pk: int) -> HttpResponse:
    person = get_object_or_404(Person, pk=pk)
    return _show_new_link(request, person) if request.method == "POST" else redirect("person", pk)


def delete_person(request: HttpRequest, pk: int) -> HttpResponse:
    person = get_object_or_404(Person, pk=pk)
    if request.method != "POST":
        return render(request, "panel/delete_person.html", {"page": "people", "person": person})
    person.delete()
    messages.success(request, f"{person} is deleted.")
    return redirect("people")


def delete_place(request: HttpRequest, pk: int, place_pk: int) -> HttpResponse:
    person = get_object_or_404(Person, pk=pk)
    place, number = next((found for found in person.numbered_places() if found[0].pk == place_pk), (None, None))
    if not place:
        raise Http404
    if request.method != "POST":
        shown = {"page": "people", "person": person, "place": place, "text": place_text(place, number)}
        return render(request, "panel/delete_place.html", shown)
    _tell(request, person, place_removed_text(person, place, number))
    with judging_after(person):
        place.delete()
    messages.success(request, "The place is deleted.")
    return redirect("person", pk)


def _sent_this_week() -> dict[int, int]:
    return sent_since(midnight(timezone.localdate() - timedelta(days=6)))


def _show_new_link(request: HttpRequest, person: Person) -> HttpResponse:
    try:
        request.session[NEW_LINK] = (person.pk, person.invite())
    except ImproperlyConfigured as error:
        messages.error(request, f"There is no link: {error}")
    return redirect("person", person.pk)


def _new_link_once(request: HttpRequest, pk: int) -> str:
    owner, link = request.session.get(NEW_LINK, (None, ""))
    if owner != pk:
        return ""
    del request.session[NEW_LINK]
    return link


def _after(person: Person) -> str:
    if not person.active:
        return f"{person} is paused."
    if not person.municipalities:
        return f"{person} is not paused now. Choose a town, else there are no homes."
    return f"{person} gets homes again."


def _save(request: HttpRequest, person: Person, form: PersonForm) -> None:
    if form.changed_data:
        _tell_and_save(request, person, **form.values_of(form.changed_data))
        messages.success(request, "The changes are saved.")
    else:
        messages.info(request, "Nothing changed.")


def _tell_and_save(request: HttpRequest, person: Person, **values: object) -> None:
    """The message goes first, so that new homes arrive after it."""
    for name, value in values.items():
        setattr(person, name, value)
    news = [name for name in values if name in ("active", *QUESTIONS)]
    if news:
        _tell(request, person, changes_text(person, news))
    save_and_judge(person, **values)


def _tell(request: HttpRequest, person: Person, text: str) -> None:
    if not person.chat_id:
        return
    if send_text(person.chat_id, text):
        messages.info(request, f"{person} got a message about the change.")
    else:
        messages.warning(request, f"The change is saved, but {person} did not get the message.")
