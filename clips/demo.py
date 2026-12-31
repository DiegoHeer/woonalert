"""The admin panel with made-up people and homes, at a fixed moment. record.mjs films it.

Run it with `uv run --with time-machine==3.6.0 python clips/demo.py <port>`. It prints the cookie of a logged-in admin.
"""

import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

import time_machine

NOW = datetime(2027, 3, 18, 20, 4, tzinfo=ZoneInfo("Europe/Amsterdam"))
NOWHERE = "http://127.0.0.1:9"


def prepare() -> None:
    """Work in an empty folder, so that a real .env file or database is never used."""
    folder = tempfile.mkdtemp(prefix="woonalert-clips-")
    os.chdir(folder)
    os.environ |= {
        "DEBUG": "true",
        "DATABASE_PATH": f"{folder}/app.sqlite3",
        "TELEGRAM_BOT_NAME": "woonalert_demo_bot",
        "TELEGRAM_BOT_TOKEN": "1:demo",
        "TELEGRAM_API_URL": NOWHERE,
        "RIJNMOND_URL": NOWHERE,
        "HAAGLANDEN_URL": NOWHERE,
        "DJANGO_SETTINGS_MODULE": "config.settings",
    }
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import django
    from django.core.management import call_command

    django.setup()
    call_command("migrate", verbosity=0)


def admin_cookie() -> str:
    from django.contrib.auth.models import User
    from django.test import Client

    client = Client()
    client.force_login(User.objects.create_superuser("admin"))
    return client.cookies["sessionid"].value


def add_people() -> None:
    from people.models import Person

    wishes = [
        {"name": "Anna", "municipalities": ["Delft", "Rijswijk"], "max_rent": 960, "min_bedrooms": 2, "people": 2},
        {"name": "Noor", "municipalities": ["Rotterdam", "Schiedam"], "max_rent": 1264, "people": 3, "children": 1},
        {"name": "Tom", "municipalities": ["Delft", "Rotterdam", "Schiedam"], "max_rent": 900, "birth_year": 1994},
    ]
    for chat_id, wish in enumerate(wishes, start=1):
        Person.objects.create(chat_id=chat_id, setup_done=True, **wish)


def add_homes() -> None:
    from homes.models import Home
    from sites.base import Allocation

    street = "Voorbeeld"
    # site, street, number, town, rent, bedrooms, allocation, days ago, hour, minute, more
    homes = [
        ("rijnmond", "straat", 12, "Rotterdam", 741, 2, Allocation.DIRECT_KANS, 0, 20, 1, {}),
        ("rijnmond", "plein", 7, "Schiedam", 868, 3, Allocation.DIRECT_KANS, 0, 20, 1, {}),
        ("rijnmond", "laan", 3, "Rotterdam", 1050, 2, Allocation.DIRECT_KANS, 0, 20, 1, {}),
        ("haaglanden", "hof", 21, "Delft", 812, 2, Allocation.LOTTERY, 0, 18, 0, {}),
        ("haaglanden", "kade", 48, "Rijswijk", 745, 1, Allocation.WAITING_TIME, 0, 12, 0, {"min_age": 65}),
        ("rijnmond", "weg", 5, "Schiedam", 890, 2, Allocation.LOTTERY, 0, 10, 0, {}),
        ("haaglanden", "pad", 16, "Rijswijk", 930, 3, Allocation.LOTTERY, 1, 14, 0, {}),
        ("rijnmond", "singel", 30, "Rotterdam", 702, 1, Allocation.DIRECT_KANS, 1, 20, 1, {}),
        ("rijnmond", "dijk", 9, "Rotterdam", 1190, 3, Allocation.LOTTERY, 2, 16, 0, {}),
        ("haaglanden", "dreef", 2, "Delft", 899, 2, Allocation.FIRST_TO_RESPOND, 3, 8, 0, {}),
        ("rijnmond", "gracht", 77, "Schiedam", 655, 2, Allocation.DIRECT_KANS, 4, 20, 1, {}),
        ("haaglanden", "steeg", 14, "Delft", 780, 2, Allocation.LOTTERY, 6, 10, 0, {}),
    ]
    for site, kind, number, town, rent, bedrooms, allocation, ago, hour, minute, more in homes:
        seen = NOW.replace(hour=hour, minute=minute, second=20) - timedelta(days=ago)
        Home.objects.create(
            site=site,
            external_id=f"{kind}-{number}",
            url="https://example.com",
            address=f"{street}{kind} {number}",
            place=town,
            municipality=town,
            rent=rent,
            bedrooms=bedrooms,
            allocation=allocation,
            closes_at=NOW + timedelta(days=5),
            photo_url=picture(number),
            first_seen=seen,
            last_seen=NOW,
            **more,
        )


def picture(number: int) -> str:
    wall, sky = [("#3f8a6f", "#d9ebe3"), ("#c98f5e", "#dfe9f2"), ("#7d8fa9", "#f1e8da")][number % 3]
    roof = "M20 90V44l40-26 40 26v46z" if number % 2 else "M24 90V24h72v66z"
    window = "M36 50h14v16H36zM70 50h14v16H70z"
    drawing = (
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 120 90'><path fill='{sky}' d='M0 0h120v90H0z'/>"
        f"<path fill='{wall}' d='{roof}'/><path fill='#fff' d='{window}'/></svg>"
    )
    return "data:image/svg+xml," + quote(drawing)


def add_checks() -> None:
    from homes.checking import CHECK_TIMES
    from homes.models import SiteCheck
    from sites.registry import READERS

    for planned in CHECK_TIMES:
        started = datetime.combine(NOW.date(), planned, NOW.tzinfo)
        for site in READERS:
            failed = site == "haaglanden" and planned.hour == 16
            SiteCheck.objects.create(
                site=site,
                started_at=started,
                finished_at=started + timedelta(seconds=9),
                ok=not failed,
                home_count=0 if failed else 6,
                error="The site did not answer" if failed else "",
            )


def send_homes() -> None:
    """The real rules decide which homes fit. The fitting ones count as sent soon after they appeared."""
    from homes.checking import rejudge
    from homes.models import Match
    from people.models import Person

    for person in Person.objects.all():
        rejudge(person)
    for match in Match.objects.filter(fits=True).select_related("home"):
        match.sent_at = match.home.first_seen + timedelta(seconds=30)
        match.save()


def serve(port: int) -> None:
    from django.contrib.staticfiles.handlers import StaticFilesHandler
    from django.core.servers.basehttp import WSGIServer, run
    from django.core.wsgi import get_wsgi_application

    run("127.0.0.1", port, StaticFilesHandler(get_wsgi_application()), threading=True, server_cls=WSGIServer)


if __name__ == "__main__":
    with time_machine.travel(NOW):
        prepare()
        add_people()
        add_homes()
        add_checks()
        send_homes()
        print(admin_cookie(), flush=True)
        serve(int(sys.argv[1]))
