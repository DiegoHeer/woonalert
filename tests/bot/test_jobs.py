from datetime import UTC, datetime

from asgiref.sync import async_to_sync

from bot.app import build_app
from config.health import bot_alive


def test_bot_shows_it_is_alive_as_soon_as_telegram_answers(telegram, settings, tmp_path):
    settings.DATA_DIR = tmp_path

    async def start() -> None:
        app = build_app()
        await app.initialize()
        await app.post_init(app)
        await app.shutdown()

    async_to_sync(start)()
    assert bot_alive(datetime.now(UTC))
