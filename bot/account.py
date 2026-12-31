"""Which Telegram bot this install is: from the settings, or else from the panel."""

from dataclasses import dataclass

from telegram import Bot

from bot.models import SavedBot
from config.env import env
from config.logs import keep_out_of_logs


@dataclass(frozen=True)
class Account:
    token: str
    name: str
    from_settings: bool
    refused: bool = False


def account() -> Account | None:
    if env.telegram_bot_token:
        return Account(env.telegram_bot_token, env.telegram_bot_name, from_settings=True)
    saved = SavedBot.objects.first()
    if saved is None:
        return None
    keep_out_of_logs(saved.token)
    return Account(saved.token, saved.name, from_settings=False, refused=saved.refused)


def new_client(token: str) -> Bot:
    return Bot(token, base_url=f"{env.telegram_api_url}/bot")
