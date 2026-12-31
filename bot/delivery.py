import asyncio
from collections.abc import Iterator
from dataclasses import dataclass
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
    for person, messages in await sync_to_async(lambda: list(_waiting()))():
        try:
            await _send_all(bot, person, messages)
        except RetryAfter as error:
            await asyncio.sleep(_seconds(error.retry_after))
            return


async def _send_all(bot: Bot, person: Person, messages: list[Message]) -> None:
    for message in messages:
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
            continue
        except TelegramError as error:
            logger.warning("Could not reach person {}: {}", person.pk, error)
            return
        await Match.objects.filter(pk__in=[match.pk for match in message.matches]).aupdate(sent_at=timezone.now())


def _waiting() -> Iterator[tuple[Person, list[Message]]]:
    still_open = Q(home__closes_at=None) | Q(home__closes_at__gt=timezone.now())
    for person in Person.objects.ready():
        matches = person.matches.filter(still_open, fits=True, sent_at=None, home__online=True).select_related("home")
        with override(person.language):
            yield person, _messages(list(matches.order_by("pk")))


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
