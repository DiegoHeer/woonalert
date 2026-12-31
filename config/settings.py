from pathlib import Path
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured
from loguru import logger

from config.env import env
from config.logs import write_log

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = BASE_DIR / env.database_path
DATA_DIR = DATABASE_PATH.parent
DATA_DIR.mkdir(parents=True, exist_ok=True)

DEBUG = env.debug
SECRET_KEY = env.django_secret_key or ("insecure-development-key" if DEBUG else "")
if not SECRET_KEY:
    raise ImproperlyConfigured("Set DJANGO_SECRET_KEY")

# localhost stays allowed for the container's own health check.
ALLOWED_HOSTS = ["localhost", "127.0.0.1", urlsplit(env.app_url).hostname or ""]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "homes",
    "people",
    "bot",
]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware"]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DATABASE_PATH,
        "OPTIONS": {
            "transaction_mode": "IMMEDIATE",
            "timeout": 5,
            "init_command": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;",
        },
    }
}

LANGUAGE_CODE = "en"
LANGUAGES = [("en", "English"), ("nl", "Nederlands")]
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "Europe/Amsterdam"
USE_TZ = True

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"token_free": {"()": "config.logs.TokenFreeFormatter"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "token_free"}},
    "root": {"handlers": ["console"], "level": env.log_level},
    # Telegram request URLs contain the bot token, and httpx logs every URL at INFO.
    # The scheduler logs every run of every job.
    "loggers": {name: {"level": "WARNING"} for name in ("httpx", "httpcore", "apscheduler")},
}

logger.remove()
# diagnose would print variable values, such as an income, in a traceback
logger.add(write_log, level=env.log_level, diagnose=False)
