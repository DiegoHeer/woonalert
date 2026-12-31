import os
import sys
from time import sleep

from django.core.management.base import BaseCommand, CommandError
from loguru import logger
from telegram import Update
from telegram.error import InvalidToken
from telegram.ext import Application

from bot.account import Account, account
from bot.app import CONNECTED, build_app
from bot.jobs import NEW_TOKEN, schedule
from bot.models import SavedBot
from config.health import beat

SECONDS_BETWEEN_LOOKS = 2


class Command(BaseCommand):
    help = "Run the bot"

    def handle(self, *args: object, **options: object) -> None:
        bot = _wait_for_token()
        app = build_app(bot.token)
        schedule(app)
        try:
            run(app)
        except InvalidToken:
            if CONNECTED not in app.bot_data:
                _refused(bot)
        if NEW_TOKEN in app.bot_data:
            restart()


def run(app: Application) -> None:
    app.run_polling(allowed_updates=[Update.MESSAGE, Update.CALLBACK_QUERY], bootstrap_retries=-1)


def restart() -> None:
    """Start this process again, so that nothing of the old bot stays. The web server keeps running."""
    os.execv(sys.executable, [sys.executable, *sys.argv])


def _refused(bot: Account) -> None:
    if bot.from_settings:
        raise CommandError("Telegram refused TELEGRAM_BOT_TOKEN") from None
    logger.error("Telegram refused the token from the panel. Paste a new one on the Bot page of the panel.")
    SavedBot.objects.filter(token=bot.token).update(refused=True)
    _wait_for_token()
    restart()


def _wait_for_token() -> Account:
    """With a heartbeat: some proxies hide an unhealthy container, and the panel is where the token comes from."""
    while (bot := account()) is None or bot.refused:
        beat()
        sleep(SECONDS_BETWEEN_LOOKS)
    return bot
