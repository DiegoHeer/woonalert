from django.contrib import messages
from django.contrib.auth import logout
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from bot.account import account
from homes.checking import run_check
from homes.overview import person_weeks, week_days
from panel.today import Day, last_homes_sent, site_days, status_lines, title
from sites.registry import READERS


def today(request: HttpRequest) -> HttpResponse:
    bot = account()
    if bot is None or bot.refused:
        return redirect("telegram")
    day = Day.chosen(request.GET.get("day", ""))
    sites = site_days(day)
    shown = {
        "page": "today",
        "day": day,
        "title": title(day, sites),
        "status": status_lines(day, sites),
        "sites": sites,
        "days": week_days(day.date),
        "weeks": person_weeks(day.date),
        "homes": last_homes_sent(),
    }
    return render(request, "panel/today.html", shown)


def check_now(request: HttpRequest, code: str) -> HttpResponse:
    if code not in READERS:
        raise Http404
    if request.method == "POST":  # after a new sign-in, the browser asks with GET
        _check(request, code)
    return redirect("today")


@require_POST
def log_out(request: HttpRequest) -> HttpResponse:
    logout(request)
    return redirect("logged_out")


def logged_out(request: HttpRequest) -> HttpResponse:
    return render(request, "panel/logged_out.html")


def _check(request: HttpRequest, code: str) -> None:
    name = READERS[code].name
    try:
        check = run_check(code, wait=False)
    except BlockingIOError:
        messages.info(request, f"{name} is being checked at this moment. Look again in a minute.")
        return
    if check.ok:
        messages.success(request, f"{name} works: {check.home_count} homes online.")
    else:
        messages.error(request, f"{name} failed: {check.error}")
