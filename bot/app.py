from asgiref.sync import sync_to_async
from django.core.exceptions import ImproperlyConfigured
from django.utils.translation import gettext as _
from django.utils.translation import override
from loguru import logger
from telegram.error import TelegramError
from telegram.ext import Application, ApplicationBuilder

from bot.handlers import add_handlers
from config.env import env
from config.health import beat


def build_app() -> Application:
    if not env.telegram_bot_token:
        raise ImproperlyConfigured("Set TELEGRAM_BOT_TOKEN")
    builder = ApplicationBuilder().token(env.telegram_bot_token).base_url(f"{env.telegram_api_url}/bot")
    app = builder.post_init(_connected).build()
    add_handlers(app)
    return app


async def _connected(app: Application) -> None:
    try:
        for language in (None, "nl"):
            await app.bot.set_my_commands(await sync_to_async(_commands)(language or "en"), language_code=language)
    except TelegramError as error:
        logger.warning("The command menu is not set: {}", error)
    beat()  # the first heartbeat job can be a minute away


def _commands(language: str) -> list[tuple[str, str]]:
    with override(language):
        return [
            ("settings", _("See or change your settings")),
            ("today", _("Homes of today")),
            ("pause", _("Pause the messages")),
            ("help", _("What can I do?")),
            ("delete", _("Erase my data")),
        ]
