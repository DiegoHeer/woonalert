import time

from django.core.management.base import BaseCommand

from config.health import beat


class Command(BaseCommand):
    help = "Run the bot"

    def handle(self, *args: object, **options: object) -> None:
        while True:
            beat()
            time.sleep(60)
