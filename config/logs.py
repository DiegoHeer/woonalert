import logging
import sys

from config.env import env

_tokens: set[str] = set()


class TokenFreeFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return hide_token(super().format(record))


def write_log(text: str) -> None:
    sys.stderr.write(hide_token(text))


def hide_token(text: str) -> str:
    """Telegram errors and request URLs can contain the bot token."""
    for token in filter(None, (env.telegram_bot_token, *_tokens)):
        text = text.replace(token, "<token>")
    return text


def keep_out_of_logs(token: str) -> None:
    """For a token that is not in the settings."""
    _tokens.add(token)
