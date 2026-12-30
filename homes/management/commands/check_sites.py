from django.core.management.base import BaseCommand, CommandError, CommandParser

from sites.base import SiteError, SiteReader, new_client
from sites.registry import READERS


class Command(BaseCommand):
    help = "Read the housing sites and print what is online"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--site", choices=READERS, help="only this site")
        parser.add_argument("--dry-run", action="store_true", help="print the homes and store nothing")

    def handle(self, *args: object, **options: str | bool | None) -> None:
        if not options["dry_run"]:
            raise CommandError("Only --dry-run works for now")
        chosen = [READERS[options["site"]]] if options["site"] else READERS.values()
        failed = [reader.code for reader in chosen if not self._print_homes(reader)]
        if failed:
            raise CommandError(f"Could not read: {', '.join(failed)}")

    def _print_homes(self, reader: SiteReader) -> bool:
        try:
            with new_client() as client:
                found = reader.fetch(client)
        except SiteError as error:
            self.stderr.write(f"{reader.code}: {error}")
            return False
        self.stdout.write(f"{reader.code}: {len(found.homes)} homes, {found.skipped} unreadable")
        for home in found.homes:
            self.stdout.write(
                f"  {home.address}, {home.place} ({home.municipality or 'unknown'})"
                f" | rent {home.rent} | bedrooms {home.bedrooms} | {home.allocation} | {home.url}"
            )
        return True
