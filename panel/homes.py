import re
from datetime import date

from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Prefetch, Q, QuerySet
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from homes.models import Home, Match
from panel.forms import HomeFilters
from people.models import Person

ON_A_PAGE = 30


def homes(request: HttpRequest) -> HttpResponse:
    form = HomeFilters(request.GET)
    chosen = form.chosen()
    matches = Match.objects.filter(person=chosen["person"]) if chosen["person"] else Match.objects.all()
    found = _found(matches, **chosen)
    shown = {
        "page": "homes",
        "form": form,
        "chosen": chosen,
        "filtered": any(chosen.values()),
        "online": found.not_gone().count(),
        "homes": Paginator(_with_matches(found, matches), ON_A_PAGE).get_page(request.GET.get("page")),
    }
    return render(request, "panel/homes.html", shown)


def _found(
    matches: QuerySet[Match], q: str, person: Person | None, site: str, result: str, day: date | None
) -> QuerySet[Home]:
    homes = Home.objects.order_by("-first_seen", "-pk")
    if site:
        homes = homes.filter(site=site)
    for word in map(re.escape, q.split()):  # SQLite finds "één" in "Één" only with a regular expression
        homes = homes.filter(Q(address__iregex=word) | Q(place__iregex=word) | Q(municipality__iregex=word))
    judged = matches.filter(home=OuterRef("pk"))
    if result == "sent":
        return homes.filter(Exists(judged.filter(sent_at__date=day) if day else judged.exclude(sent_at=None)))
    if result == "hidden":
        return homes.filter(Exists(judged), ~Exists(judged.filter(Q(fits=True) | Q(sent_at__isnull=False))))
    return homes.filter(Exists(judged)) if person else homes


def _with_matches(homes: QuerySet[Home], matches: QuerySet[Match]) -> QuerySet[Home]:
    matches = matches.select_related("person").order_by("person__name", "person").prefetch_related("person__places")
    return homes.prefetch_related(Prefetch("matches", matches, "shown_matches"))
