import asyncio
from collections import deque
from dataclasses import dataclass, replace
from datetime import timedelta

from asgiref.sync import sync_to_async
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import override
from loguru import logger
from telegram import Bot, InlineKeyboardMarkup, LinkPreviewOptions
from telegram.constants import ParseMode
from telegram.error import BadRequest, Forbidden, RetryAfter, TelegramError

from bot.render import home_message, list_messages
from homes.models import Match
from people.models import Person

LIST_FROM = 6


@dataclass(frozen=True)
class Message:
    text: str
    matches: list[Match]
    keyboard: InlineKeyboardMarkup | None = None
    photo_url: str | None = None

    @property
    def preview(self) -> LinkPreviewOptions:
        """A preview shows a picture without the short text limit of a photo message."""
        if not self.photo_url:
            return LinkPreviewOptions(is_disabled=True)
        return LinkPreviewOptions(url=self.photo_url, prefer_large_media=True, show_above_text=True)


async def deliver(bot: Bot) -> None:
    """Send every waiting home. What cannot be sent now stays waiting for the next round."""
    for person in await sync_to_async(lambda: list(Person.objects.ready()))():
        try:
            await _send_all(bot, person)
        except RetryAfter as error:
            await asyncio.sleep(_seconds(error.retry_after))
            return
        except Exception:
            logger.exception("Could not send the homes of person {}", person.pk)


async def _send_all(bot: Bot, person: Person) -> None:
    messages = deque(await sync_to_async(_waiting)(person))
    while messages:
        message = messages.popleft()
        if not await sync_to_async(_still_right)(person, message):
            return  # the next round starts again with the new settings
        try:
            await bot.send_message(
                person.chat_id,
                message.text,
                reply_markup=message.keyboard,
                parse_mode=ParseMode.HTML,
                link_preview_options=message.preview,
            )
        except Forbidden:
            logger.info("Person {} blocked the bot and is now inactive", person.pk)
            await Person.objects.filter(pk=person.pk).aupdate(active=False)
            return
        except RetryAfter:
            raise
        except BadRequest as error:
            logger.error("Telegram refused a message for person {}: {}", person.pk, error)
            messages.extendleft(reversed(await sync_to_async(_simpler)(person, message)))
            continue
        except TelegramError as error:
            logger.warning("Could not reach person {}: {}", person.pk, error)
            return
        await Match.objects.filter(pk__in=[match.pk for match in message.matches]).aupdate(sent_at=timezone.now())


def _waiting(person: Person) -> list[Message]:
    still_open = Q(home__closes_at=None) | Q(home__closes_at__gt=timezone.now())
    matches = person.matches.filter(still_open, fits=True, sent_at=None, home__online=True).select_related("home")
    with override(person.language):
        return _messages(list(matches.order_by("pk")))


def _still_right(person: Person, message: Message) -> bool:
    ids = [match.pk for match in message.matches]
    waiting = person.matches.filter(pk__in=ids, fits=True, sent_at=None).count()
    return waiting == len(ids) and Person.objects.ready().filter(pk=person.pk).exists()


def _simpler(person: Person, message: Message) -> list[Message]:
    """What to try after a refusal: a list as single homes, a home without its picture."""
    if len(message.matches) > 1:
        with override(person.language):
            return [_home(match) for match in message.matches]
    return [replace(message, photo_url=None)] if message.photo_url else []


def _messages(matches: list[Match]) -> list[Message]:
    if len(matches) >= LIST_FROM:
        title = _("%(count)s homes fit you") % {"count": len(matches)}
        return [Message(text, shown) for text, shown in list_messages(matches, title)]
    return [_home(match) for match in matches]


def _home(match: Match) -> Message:
    text, keyboard = home_message(match)
    return Message(text, [match], keyboard, match.home.photo_url)


def _seconds(value: int | timedelta) -> float:
    return value.total_seconds() if isinstance(value, timedelta) else value
