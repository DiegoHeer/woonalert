import os
import subprocess
import sys
import traceback
from datetime import UTC, datetime, time, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from asgiref.sync import async_to_sync
from django.core.management import CommandError, call_command
from django.db import DatabaseError
from django.utils import timezone

from bot import jobs
from bot.app import build_app
from config.env import env
from config.health import bot_alive
from homes.models import Home, SiteCheck
from sites.base import Allocation
from tests.bot.conftest import CHAT, add_person

pytestmark = pytest.mark.django_db

ADMIN = 9000
AMSTERDAM = ZoneInfo("Europe/Amsterdam")


def run_job(job) -> None:
    async def run() -> None:
        app = build_app("1:test")
        await app.initialize()
        await job(SimpleNamespace(bot=app.bot))
        await app.shutdown()

    async_to_sync(run)()


@pytest.fixture(autouse=True)
def same_thread(monkeypatch) -> None:
    """The test database lives in one thread."""
    monkeypatch.setattr(jobs, "in_background", jobs.sync_to_async)


@pytest.fixture
def checks(monkeypatch) -> dict[str, bool]:
    """Results of the next site checks. No real site is read."""
    results = {"rijnmond": True, "haaglanden": True}
    monkeypatch.setattr(env, "admin_chat_id", ADMIN)

    def check(code: str) -> SiteCheck:
        ok = results[code]
        return SiteCheck.objects.create(site=code, ok=ok, error="" if ok else "broken", finished_at=timezone.now())

    monkeypatch.setattr(jobs, "run_check", check)
    return results


def test_check_times(telegram):
    app = build_app("1:test")
    jobs.schedule(app)
    times = {
        (str(field[5]), str(field[6]))
        for job in app.job_queue.jobs()
        if job.name == "check_sites"
        for field in [job.job.trigger.fields]
    }
    assert times == {(str(hour), "0") for hour in (8, 10, 12, 14, 16, 18)} | {("19", "50"), ("20", "1")}
    assert all(str(job.job.trigger.timezone) == "Europe/Amsterdam" for job in app.job_queue.jobs("check_sites"))


@pytest.mark.parametrize(
    ("first_seen", "published", "ok", "repeated"),
    [
        ("20:01", "20:00", True, False),
        ("20:01", "20:00", False, True),
        ("20:01", "14:00", True, True),
        ("18:00", "20:00", True, True),  # Rijnmond shows some homes of 20:00 hours before
    ],
)
def test_evening_check_repeats_only_when_needed(
    telegram, checks, add_home, monkeypatch, first_seen, published, ok, repeated
):
    now = datetime(2027, 1, 5, 20, 3, tzinfo=AMSTERDAM)
    monkeypatch.setattr(jobs.timezone, "localtime", lambda: now)
    seen_at, published_at = (
        datetime.combine(now, time.fromisoformat(text), AMSTERDAM) for text in (first_seen, published)
    )
    for site in checks:
        home = add_home(site=site, published_at=published_at)
        Home.objects.filter(pk=home.pk).update(first_seen=seen_at)
        SiteCheck.objects.create(site=site, ok=ok, finished_at=now)
    run_job(jobs.repeat_evening_check)
    assert (SiteCheck.objects.count() == 4) is repeated


def test_admin_hears_after_two_failures_once_and_on_recovery(telegram, checks):
    checks["rijnmond"] = False
    counts = []
    for ok in (False, False, False, True, True):
        checks["rijnmond"] = ok
        run_job(jobs.check_sites)
        counts.append(len(telegram.sent(ADMIN)))
    assert counts == [0, 1, 1, 2, 2]
    assert "rijnmond" in telegram.sent(ADMIN)[0]["text"].lower()
    assert SiteCheck.objects.filter(site="haaglanden").count() == 5


def test_failure_to_reach_the_admin_does_not_stop_the_checks(telegram, checks):
    checks["rijnmond"] = False
    telegram.failures[ADMIN] = (403, {"description": "Forbidden"})
    run_job(jobs.check_sites)
    run_job(jobs.check_sites)
    assert SiteCheck.objects.filter(site="haaglanden").count() == 2


def test_directkans_reminder_only_for_people_with_rijnmond_towns_and_setting_on(telegram):
    add_person(CHAT)
    add_person(2, municipalities=["Den Haag"])
    add_person(3, directkans_reminder=False)
    add_person(4, active=False)
    add_person(5, language="nl")
    run_job(jobs.remind_directkans)
    assert [bool(telegram.sent(chat)) for chat in (CHAT, 2, 3, 4, 5)] == [True, False, False, False, True]


def test_old_homes_are_deleted(telegram, add_home):
    home = add_home(allocation=Allocation.LOTTERY)
    home.last_seen = timezone.now() - timedelta(days=100)
    home.save()
    run_job(jobs.delete_unseen_homes)
    assert not type(home).objects.exists()


def start_bot() -> None:
    async def start() -> None:
        app = build_app("1:test")
        await app.initialize()
        await app.post_init(app)
        await app.shutdown()

    async_to_sync(start)()


def test_bot_shows_it_is_alive_as_soon_as_telegram_answers(telegram, settings, tmp_path):
    settings.DATA_DIR = tmp_path

    start_bot()
    assert bot_alive(datetime.now(UTC))


def test_bot_starts_without_its_command_menu(telegram, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    telegram.refused["setMyCommands"] = (429, {"description": "Too Many", "parameters": {"retry_after": 9}})
    start_bot()
    assert bot_alive(datetime.now(UTC))


def test_refused_token_never_reaches_the_log():
    token = "123456:never-in-the-log"
    code = f"""
import django; django.setup()
import logging
from loguru import logger
from telegram.error import InvalidToken
error = InvalidToken("The token `{token}` was rejected by the server.")
logger.warning("problem: {{}}", error)
try: raise error
except InvalidToken: logging.getLogger("telegram").exception("refused")
"""
    settings = {"DJANGO_SETTINGS_MODULE": "config.settings", "TELEGRAM_BOT_TOKEN": token}
    result = subprocess.run([sys.executable, "-c", code], env=os.environ | settings, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stderr.count("rejected by the server") == 2
    assert token not in result.stderr


def test_refused_token_stops_the_bot_with_a_clear_text(telegram):
    telegram.refused["getMe"] = (401, {"description": "Unauthorized"})
    with pytest.raises(CommandError, match="TELEGRAM_BOT_TOKEN") as stopped:
        call_command("runbot")
    assert "1:test" not in "".join(traceback.format_exception(stopped.value))


def test_admin_hears_later_when_telegram_was_down(telegram, checks):
    telegram.failures[ADMIN] = (502, {"description": "Bad Gateway"})
    checks["rijnmond"] = False
    for _ in range(3):
        run_job(jobs.check_sites)
    telegram.failures.clear()
    run_job(jobs.check_sites)
    assert "failed 4 times" in telegram.sent(ADMIN)[0]["text"]

    telegram.failures[ADMIN] = (502, {"description": "Bad Gateway"})
    checks["rijnmond"] = True
    run_job(jobs.check_sites)
    telegram.failures.clear()
    run_job(jobs.check_sites)
    run_job(jobs.check_sites)
    assert [text["text"] for text in telegram.sent(ADMIN)[1:]] == ["✅ Woonnet Rijnmond works again."]


@pytest.mark.parametrize("job", [jobs.check_sites, jobs.repeat_evening_check])
def test_crash_at_one_site_does_not_skip_the_other(telegram, checks, monkeypatch, job):
    good_check = jobs.run_check

    def check(code: str) -> SiteCheck:
        if code == "rijnmond":
            raise DatabaseError("database is locked")
        return good_check(code)

    monkeypatch.setattr(jobs, "run_check", check)
    run_job(job)
    assert SiteCheck.objects.get().site == "haaglanden"
