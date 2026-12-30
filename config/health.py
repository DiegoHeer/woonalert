from datetime import UTC, datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.http import HttpRequest, JsonResponse

HEARTBEAT_LIMIT = timedelta(minutes=5)


def beat() -> None:
    _heartbeat_file().touch()


def bot_alive(now: datetime) -> bool:
    try:
        last_beat = datetime.fromtimestamp(_heartbeat_file().stat().st_mtime, UTC)
    except FileNotFoundError:
        return False
    return now - last_beat < HEARTBEAT_LIMIT


def health(_request: HttpRequest) -> JsonResponse:
    bot = bot_alive(datetime.now(UTC))
    return JsonResponse({"web": True, "bot": bot}, status=200 if bot else 503)


def _heartbeat_file() -> Path:
    return Path(settings.DATA_DIR) / "bot.heartbeat"
