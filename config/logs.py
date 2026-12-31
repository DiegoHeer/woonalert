import logging
import sys

from config.env import env


class TokenFreeFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return hide_token(super().format(record))


def write_log(text: str) -> None:
    sys.stderr.write(hide_token(text))


def hide_token(text: str) -> str:
    """Telegram errors and request URLs can contain the bot token."""
    return text.replace(env.telegram_bot_token, "<token>") if env.telegram_bot_token else text
