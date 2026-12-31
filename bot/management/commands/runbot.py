from django.core.management.base import BaseCommand, CommandError
from telegram import Update
from telegram.error import InvalidToken

from bot.app import build_app
from bot.jobs import schedule


class Command(BaseCommand):
    help = "Run the bot"

    def handle(self, *args: object, **options: object) -> None:
        app = build_app()
        schedule(app)
        try:
            app.run_polling(allowed_updates=[Update.MESSAGE, Update.CALLBACK_QUERY], bootstrap_retries=-1)
        except InvalidToken:
            raise CommandError("Telegram refused TELEGRAM_BOT_TOKEN") from None
