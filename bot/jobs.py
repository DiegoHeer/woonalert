from collections.abc import Callable
from datetime import datetime, time
from typing import Any

from asgiref.sync import sync_to_async
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import override
from loguru import logger
from telegram import Bot
from telegram.ext import Application, ContextTypes

from bot.account import account
from bot.delivery import deliver
from bot.notify import try_to_send
from config.env import env
from config.health import beat
from homes.checking import CHECK_TIMES, delete_old_homes, failures_in_a_row, run_check
from homes.models import Home, SiteCheck
from people.models import Person
from sites.registry import READERS

REPEAT_TIMES = [time(20, 3), time(20, 6)]
NEW_HOMES_AT = time(20)
FAILURES_TO_REPORT = 2
NEW_TOKEN = "new token"
ON_TIME = {"misfire_grace_time": 120}


def schedule(app: Application) -> None:
    def daily(job: Callable[..., Any], *times: time) -> None:
        for moment in times:
            at = moment.replace(tzinfo=timezone.get_default_timezone())
            app.job_queue.run_daily(job, at, name=job.__name__, job_kwargs=ON_TIME)

    app.job_queue.run_repeating(heartbeat, 60, first=1, job_kwargs=ON_TIME)
    app.job_queue.run_repeating(restart_on_new_token, 5, first=5, job_kwargs=ON_TIME)
    app.job_queue.run_repeating(deliver_homes, env.delivery_seconds, first=1, job_kwargs=ON_TIME)
    daily(check_sites, *CHECK_TIMES)
    daily(repeat_evening_check, *REPEAT_TIMES)
    daily(remind_directkans, time(19, 55))
    daily(delete_unseen_homes, time(3))


async def heartbeat(_context: ContextTypes.DEFAULT_TYPE) -> None:
    beat()


async def restart_on_new_token(context: ContextTypes.DEFAULT_TYPE) -> None:
    """The runbot command sees the new token, and starts again."""
    now = await sync_to_async(account)()
    if now and now.token != context.bot.token:
        context.application.bot_data[NEW_TOKEN] = True
        context.application.stop_running()


async def deliver_homes(context: ContextTypes.DEFAULT_TYPE) -> None:
    await deliver(context.bot)


async def check_sites(context: ContextTypes.DEFAULT_TYPE) -> None:
    for code in READERS:
        await _check(context.bot, code)


async def repeat_evening_check(context: ContextTypes.DEFAULT_TYPE) -> None:
    for code in READERS:
        if not await sync_to_async(_has_homes_of_tonight)(code):
            await _check(context.bot, code)


async def remind_directkans(context: ContextTypes.DEFAULT_TYPE) -> None:
    for chat_id, text in await sync_to_async(_reminders)():
        await try_to_send(context.bot, chat_id, text)


async def delete_unseen_homes(_context: ContextTypes.DEFAULT_TYPE) -> None:
    count = await in_background(delete_old_homes)(timezone.now())
    logger.info("Deleted {} old homes", count)


def in_background(function: Callable[..., Any]) -> Callable[..., Any]:
    """Run slow work in its own thread, so that the chat stays quick."""
    return sync_to_async(function, thread_sensitive=False)


async def _check(bot: Bot, code: str) -> None:
    try:
        check = await in_background(run_check)(code)
        await _tell_admin(bot, check)
    except Exception:
        logger.exception("{}: the check did not finish", code)


async def _tell_admin(bot: Bot, check: SiteCheck) -> None:
    text = await sync_to_async(_admin_text)(check)
    if text and env.admin_chat_id and await try_to_send(bot, env.admin_chat_id, text):
        check.reported = True
        await check.asave(update_fields=["reported"])


def _admin_text(check: SiteCheck) -> str | None:
    """News for the admin: a site that broke or works again since the last report."""
    name = READERS[check.site].name
    last_report = SiteCheck.objects.filter(site=check.site, reported=True).order_by("-pk").first()
    known_as_broken = last_report is not None and not last_report.ok
    if check.ok:
        return f"✅ {name} works again." if known_as_broken else None
    failures = failures_in_a_row(check.site)
    if known_as_broken or failures < FAILURES_TO_REPORT:
        return None
    return f"⚠️ {name} failed {failures} times in a row: {check.error[:500]}"


def _has_homes_of_tonight(code: str) -> bool:
    tonight = datetime.combine(timezone.localtime().date(), NEW_HOMES_AT, timezone.get_default_timezone())
    # Rijnmond shows some homes of 20:00 hours before: these say nothing about the others.
    new = Home.objects.filter(site=code, online=True, published_at__gte=tonight, first_seen__gte=tonight)
    return new.exists() and failures_in_a_row(code) == 0


def _reminders() -> list[tuple[int, str]]:
    towns = set(READERS["rijnmond"].municipalities)
    reminders = []
    for person in Person.objects.ready().filter(directkans_reminder=True):
        if towns & set(person.municipalities):
            with override(person.language):
                text = _("⏰ DirectKans homes appear at 20:00 at Woonnet Rijnmond. You can react until 20:15.")
            reminders.append((person.chat_id, text))
    return reminders
