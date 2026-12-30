from django.core.management.base import BaseCommand, CommandError, CommandParser

from homes.checking import run_check
from sites.base import SiteError, SiteReader, new_client
from sites.registry import READERS


class Command(BaseCommand):
    help = "Read the housing sites and store which homes fit whom"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--site", choices=READERS, help="only this site")
        parser.add_argument("--dry-run", action="store_true", help="print the homes and store nothing")

    def handle(self, *args: object, **options: str | bool | None) -> None:
        chosen = [READERS[options["site"]]] if options["site"] else READERS.values()
        check = self._print_homes if options["dry_run"] else self._check
        failed = [reader.code for reader in chosen if not check(reader)]
        if failed:
            raise CommandError(f"Could not read: {', '.join(failed)}")

    def _check(self, reader: SiteReader) -> bool:
        check = run_check(reader.code)
        if check.ok:
            self.stdout.write(f"{reader.code}: {check.home_count} homes, {check.skipped_count} unreadable")
        else:
            self.stderr.write(f"{reader.code}: {check.error}")
        return check.ok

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
