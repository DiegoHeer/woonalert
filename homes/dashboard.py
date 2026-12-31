from datetime import timedelta
from typing import Any

from django import forms
from django.contrib import messages
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.html import format_html
from django.utils.http import urlencode
from django.utils.safestring import SafeString
from unfold.widgets import INPUT_CLASSES, SELECT_CLASSES

from bot.render import describe
from homes.checking import KEEP_UNSEEN, run_check
from homes.models import Match, SiteCheck
from homes.overview import ONE_DAY, OverviewRow, daily_overview, midnight
from homes.rules import Note
from people.models import Person
from sites.registry import READERS

DAYS_SHOWN = 7
LATEST_HOMES = 20


class DayInput(forms.DateInput):
    input_type = "date"

    def __init__(self) -> None:
        super().__init__({"class": " ".join(INPUT_CLASSES)}, format="%Y-%m-%d")


class OverviewFilter(forms.Form):
    person = forms.ModelChoiceField(
        Person.objects.order_by("name"),
        required=False,
        empty_label="Everyone",
        widget=forms.Select({"class": " ".join(SELECT_CLASSES)}),
    )
    start = forms.DateField(label="From", widget=DayInput)
    end = forms.DateField(label="To", widget=DayInput)

    def clean(self) -> dict[str, Any]:
        values = super().clean()
        if self.errors:
            return values
        if values["end"] < values["start"]:
            raise forms.ValidationError("The first day must be before the last day.")
        today = timezone.localdate()
        oldest = today - KEEP_UNSEEN
        if values["start"] < oldest or values["end"] > today:
            raise forms.ValidationError(f"Choose days from {date_format(oldest)} to today. Older homes are deleted.")
        return values


def dashboard(request: HttpRequest, context: dict[str, Any]) -> dict[str, Any]:
    today = timezone.localdate()
    week = {"start": today - timedelta(days=DAYS_SHOWN - 1), "end": today}
    chosen = OverviewFilter(week | request.GET.dict())
    rows = daily_overview(**chosen.cleaned_data) if chosen.is_valid() else []
    return context | {
        "sites": [(reader, _last_check(code)) for code, reader in READERS.items()],
        "filter": chosen,
        "overview": {
            "headers": ["Day", "Person", *(reader.name for reader in READERS.values()), "Total"],
            "rows": [_overview_cells(row) for row in rows],
        },
        "latest": {"headers": ["Home", "Site", "Person", "Result"], "rows": _latest_homes()},
    }


def check_now(request: HttpRequest, code: str) -> HttpResponse:
    if code not in READERS:
        raise Http404
    if request.method == "POST":
        _check(request, code)
    return redirect("admin:index")


def _check(request: HttpRequest, code: str) -> None:
    try:
        check = run_check(code, wait=False)
    except BlockingIOError:
        messages.info(request, f"{READERS[code].name} is being checked at this moment. Look again in a minute.")
        return
    if check.ok:
        messages.success(request, f"{READERS[code].name}: {check.home_count} homes.")
    else:
        messages.error(request, f"{READERS[code].name} failed: {check.error}")


def site_name(code: str) -> str:
    return READERS[code].name if code in READERS else code


def result(match: Match) -> str:
    if match.sent_at:
        return "Sent " + date_format(timezone.localtime(match.sent_at), "D j M H:i")
    if match.fits:
        return "Not sent: the home is gone" if match.home.gone else "Not sent yet"
    return "Hidden: " + in_words(match.reasons)


def in_words(notes: list[dict[str, Any]]) -> str:
    return " · ".join(describe(Note(**note)) for note in notes)


def _last_check(code: str) -> SiteCheck | None:
    return SiteCheck.objects.filter(site=code, finished_at__isnull=False).order_by("-pk").first()


def _overview_cells(row: OverviewRow) -> list[str | SafeString]:
    sites = [
        format_html("{}{}", _count_link(row, site.count, site.site), " ⚠️" if site.check_failed else "")
        for site in row.sites
    ]
    day = date_format(row.day, "D j M").replace(" ", "\N{NO-BREAK SPACE}")
    return [day, row.person.name, *sites, _count_link(row, row.total)]


def _count_link(row: OverviewRow, count: int, site: str = "") -> str | SafeString:
    if not count:
        return "0"
    day = {"sent_at__gte": midnight(row.day).isoformat(), "sent_at__lt": midnight(row.day + ONE_DAY).isoformat()}
    query = {"person__id__exact": row.person.pk} | day | ({"home__site__exact": site} if site else {})
    return _link(f"{reverse('admin:homes_match_changelist')}?{urlencode(query)}", count)


def _latest_homes() -> list[list[str | SafeString]]:
    latest = Match.objects.select_related("home", "person").order_by("-home__first_seen", "-pk")[:LATEST_HOMES]
    return [
        [_link(match.home.url, match.home), site_name(match.home.site), match.person.name, result(match)]
        for match in latest
    ]


def _link(url: str, text: object) -> SafeString:
    return format_html('<a class="text-primary-600 underline dark:text-primary-400" href="{}">{}</a>', url, text)
