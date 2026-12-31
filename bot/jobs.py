from collections.abc import Callable
from datetime import datetime, time
from typing import Any

from asgiref.sync import sync_to_async
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import override
from loguru import logger
from telegram import Bot
from telegram.error import TelegramError
from telegram.ext import Application, ContextTypes

from bot.delivery import deliver
from config.env import env
from config.health import beat
from homes.checking import delete_old_homes, failures_in_a_row, run_check
from homes.models import Home, SiteCheck
from people.models import Person
from sites.registry import READERS

CHECK_TIMES = [time(hour) for hour in (8, 10, 12, 14, 16, 18)] + [time(19, 50), time(20, 1)]
REPEAT_TIMES = [time(20, 3), time(20, 6)]
NEW_HOMES_AT = time(20)
FAILURES_TO_REPORT = 2
ON_TIME = {"misfire_grace_time": 120}


def schedule(app: Application) -> None:
    def daily(job: Callable[..., Any], *times: time) -> None:
        for moment in times:
            at = moment.replace(tzinfo=timezone.get_default_timezone())
            app.job_queue.run_daily(job, at, name=job.__name__, job_kwargs=ON_TIME)

    app.job_queue.run_repeating(heartbeat, 60, first=1, job_kwargs=ON_TIME)
    app.job_queue.run_repeating(deliver_homes, env.delivery_seconds, first=1, job_kwargs=ON_TIME)
    daily(check_sites, *CHECK_TIMES)
    daily(repeat_evening_check, *REPEAT_TIMES)
    daily(remind_directkans, time(19, 55))
    daily(delete_unseen_homes, time(3))


async def heartbeat(_context: ContextTypes.DEFAULT_TYPE) -> None:
    beat()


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
        await _try_to_send(context.bot, chat_id, text)


async def delete_unseen_homes(_context: ContextTypes.DEFAULT_TYPE) -> None:
    count = await in_background(delete_old_homes)(timezone.now())
    logger.info("Deleted {} old homes", count)


def in_background(function: Callable[..., Any]) -> Callable[..., Any]:
    """Run slow work in its own thread, so that the chat stays quick."""
    return sync_to_async(function, thread_sensitive=False)


async def _check(bot: Bot, code: str) -> None:
    failures_before = await sync_to_async(failures_in_a_row)(code)
    check = await in_background(run_check)(code)
    if env.admin_chat_id and (text := _admin_text(check, failures_before)):
        await _try_to_send(bot, env.admin_chat_id, text)


def _admin_text(check: SiteCheck, failures_before: int) -> str | None:
    name = READERS[check.site].name
    if check.ok and failures_before >= FAILURES_TO_REPORT:
        return f"✅ {name} works again."
    if not check.ok and failures_before + 1 == FAILURES_TO_REPORT:
        return f"⚠️ {name} failed {FAILURES_TO_REPORT} times in a row: {check.error[:500]}"
    return None


def _has_homes_of_tonight(code: str) -> bool:
    tonight = datetime.combine(timezone.localtime().date(), NEW_HOMES_AT, timezone.get_default_timezone())
    published = Home.objects.filter(site=code, online=True, published_at__gte=tonight).exists()
    return published and failures_in_a_row(code) == 0


def _reminders() -> list[tuple[int, str]]:
    towns = set(READERS["rijnmond"].municipalities)
    reminders = []
    for person in Person.objects.ready().filter(directkans_reminder=True):
        if towns & set(person.municipalities):
            with override(person.language):
                text = _("⏰ DirectKans homes appear at 20:00 at Woonnet Rijnmond. You can react until 20:15.")
            reminders.append((person.chat_id, text))
    return reminders


async def _try_to_send(bot: Bot, chat_id: int, text: str) -> None:
    try:
        await bot.send_message(chat_id, text)
    except TelegramError as error:
        logger.warning("Could not send a message: {}", error)
