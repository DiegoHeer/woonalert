import os
import subprocess
import sys
import traceback
from datetime import UTC, datetime

import pytest
from asgiref.sync import async_to_sync
from django.core.management import CommandError, call_command

from bot.app import build_app
from config.health import bot_alive


def start_bot() -> None:
    async def start() -> None:
        app = build_app()
        await app.initialize()
        await app.post_init(app)
        await app.shutdown()

    async_to_sync(start)()


def test_bot_shows_it_is_alive_as_soon_as_telegram_answers(telegram, settings, tmp_path):
    settings.DATA_DIR = tmp_path

    start_bot()
    assert bot_alive(datetime.now(UTC))


def test_bot_starts_without_its_command_menu(telegram, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    telegram.refused["setMyCommands"] = (429, {"description": "Too Many", "parameters": {"retry_after": 9}})
    start_bot()
    assert bot_alive(datetime.now(UTC))


def test_refused_token_never_reaches_the_log():
    token = "123456:never-in-the-log"
    code = f"""
import django; django.setup()
import logging
from loguru import logger
from telegram.error import InvalidToken
error = InvalidToken("The token `{token}` was rejected by the server.")
logger.warning("problem: {{}}", error)
try: raise error
except InvalidToken: logging.getLogger("telegram").exception("refused")
"""
    settings = {"DJANGO_SETTINGS_MODULE": "config.settings", "TELEGRAM_BOT_TOKEN": token}
    result = subprocess.run([sys.executable, "-c", code], env=os.environ | settings, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stderr.count("rejected by the server") == 2
    assert token not in result.stderr


def test_refused_token_stops_the_bot_with_a_clear_text(telegram):
    telegram.refused["getMe"] = (401, {"description": "Unauthorized"})
    with pytest.raises(CommandError, match="TELEGRAM_BOT_TOKEN") as stopped:
        call_command("runbot")
    assert "1:test" not in "".join(traceback.format_exception(stopped.value))
