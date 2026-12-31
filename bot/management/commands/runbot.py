import os
import sys
from time import sleep

from django.core.management.base import BaseCommand, CommandError
from loguru import logger
from telegram import Update
from telegram.error import InvalidToken
from telegram.ext import Application

from bot.account import Account, account
from bot.app import build_app
from bot.jobs import schedule
from config.health import beat

SECONDS_BETWEEN_LOOKS = 2


class Command(BaseCommand):
    help = "Run the bot"

    def handle(self, *args: object, **options: object) -> None:
        bot = _wait_for_first_token()
        app = build_app(bot.token)
        schedule(app)
        try:
            run(app)
        except InvalidToken:
            if bot.from_settings:
                raise CommandError("Telegram refused TELEGRAM_BOT_TOKEN") from None
            _wait_for_other_token(bot)
        if account() != bot:
            restart()


def run(app: Application) -> None:
    app.run_polling(allowed_updates=[Update.MESSAGE, Update.CALLBACK_QUERY], bootstrap_retries=-1)


def restart() -> None:
    """Start this process again, so that nothing of the old bot stays. The web server keeps running."""
    os.execv(sys.executable, [sys.executable, *sys.argv])


def _wait_for_first_token() -> Account:
    while (bot := account()) is None:
        beat()
        sleep(SECONDS_BETWEEN_LOOKS)
    return bot


def _wait_for_other_token(refused: Account) -> None:
    """Without a heartbeat, so that /healthz shows the problem."""
    logger.error("Telegram refused the token from the panel. Paste a new one on the Bot page of the panel.")
    while account() == refused:
        sleep(SECONDS_BETWEEN_LOOKS)
