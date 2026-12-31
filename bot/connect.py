"""Connect a Telegram bot from the panel."""

import re

from asgiref.sync import async_to_sync
from django.db import transaction
from telegram.error import InvalidToken, TelegramError

from bot.account import new_client
from bot.models import SavedBot
from config.logs import keep_out_of_logs
from people.models import Person

TOKEN = re.compile(r"\d{5,}:[\w-]{20,}", re.ASCII)


class TokenRefused(Exception):
    """The text is for the admin."""


def connect(text: str) -> str:
    """Save the token when Telegram knows it. Gives the name of the bot."""
    token = text.strip()
    if not TOKEN.fullmatch(token):
        raise TokenRefused("This does not look like a token. Copy the whole token from @BotFather.")
    keep_out_of_logs(token)
    try:
        name = async_to_sync(_name_at_telegram)(token)
    except InvalidToken:
        raise TokenRefused("Telegram does not know this token. Copy it again from @BotFather.") from None
    except TelegramError:
        raise TokenRefused("Telegram could not be reached. Try again in a minute.") from None
    _save(token, name)
    return name


async def _name_at_telegram(token: str) -> str:
    async with new_client(token) as bot:
        return bot.username


@transaction.atomic
def _save(token: str, name: str) -> None:
    before = SavedBot.objects.first()
    SavedBot.objects.update_or_create(pk=1, defaults={"token": token, "name": name, "refused": False})
    if before and _bot_number(before.token) != _bot_number(token):
        Person.objects.update(chat_id=None)  # a bot cannot write to people who did not open it


def _bot_number(token: str) -> str:
    return token.split(":")[0]
