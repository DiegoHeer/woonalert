"""Which Telegram bot this install is: from the settings, or else from the panel."""

import re
from dataclasses import dataclass

from asgiref.sync import async_to_sync
from telegram import Bot
from telegram.error import InvalidToken, TelegramError

from bot.models import SavedBot
from config.env import env
from config.logs import keep_out_of_logs

TOKEN = re.compile(r"\d+:[\w-]+", re.ASCII)


class TokenRefused(Exception):
    """The text is for the admin."""


@dataclass(frozen=True)
class Account:
    token: str
    name: str
    from_settings: bool


def account() -> Account | None:
    if env.telegram_bot_token:
        return Account(env.telegram_bot_token, env.telegram_bot_name, from_settings=True)
    saved = SavedBot.objects.first()
    if saved is None:
        return None
    keep_out_of_logs(saved.token)
    return Account(saved.token, saved.name, from_settings=False)


def connect(text: str) -> Account:
    """Save the token when Telegram knows it."""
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
    SavedBot.objects.update_or_create(pk=1, defaults={"token": token, "name": name})
    return Account(token, name, from_settings=False)


def new_client(token: str) -> Bot:
    return Bot(token, base_url=f"{env.telegram_api_url}/bot")


async def _name_at_telegram(token: str) -> str:
    async with new_client(token) as bot:
        return bot.username
