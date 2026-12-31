from django.core.management.base import BaseCommand

from config.env import env
from config.passwords import code_is_needed, setup_code, setup_is_open


class Command(BaseCommand):
    help = "Tell where to choose the first password, while there is none"

    def handle(self, *args: object, **options: object) -> None:
        if setup_is_open():
            code = f" Setup code: {setup_code()}" if code_is_needed() else ""
            self.stdout.write(f"Open {env.app_url.rstrip('/')}/setup/ and choose a password.{code}")
