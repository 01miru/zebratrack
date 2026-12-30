import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.seo.helpers import file_lock

from ...client import NotConfiguredError
from ...services import RunSyncService

DEFAULT_MAX_SECONDS = 240


class Command(BaseCommand):
    """Pobiera statystyki Search Console podpiętych usług (do uruchamiania z crona).

    Przykład crona co 30 minut: `*/30 * * * * cd /app && .venv/bin/python manage.py sync_search_console`.
    Najnowsze dane każdej usługi są pobierane raz na dobę, a pozostały czas zajmuje
    historia (16 miesięcy) i sprawdzanie stron z mapy witryny w indeksie Google.
    Blokada pliku GSC_SYNC_LOCK_FILE nie pozwala na dwa równoległe uruchomienia.
    """

    help = "Pobiera statystyki i stan indeksowania stron z Google Search Console przez --max-seconds sekund."

    def add_arguments(self, parser):
        """Rejestruje argumenty komendy."""
        parser.add_argument(
            "--max-seconds",
            type=int,
            default=DEFAULT_MAX_SECONDS,
            help="Limit czasu pracy (ustaw krótszy niż odstęp crona).",
        )

    def handle(self, *args, **options):
        """Zakłada blokadę, synchronizuje usługi i wypisuje wyniki."""
        with file_lock(settings.GSC_SYNC_LOCK_FILE) as acquired:
            if not acquired:
                self.stdout.write("sync_search_console już działa - pomijam to uruchomienie.")
                return
            try:
                outcomes = RunSyncService.call(deadline=time.monotonic() + options["max_seconds"])
            except NotConfiguredError as exc:
                raise CommandError(str(exc)) from exc
        for outcome in outcomes:
            error = f" - {outcome.error}" if outcome.error else ""
            self.stdout.write(
                f"{outcome.property.site_url}: zapisano wierszy {outcome.rows}, "
                f"sprawdzono stron {outcome.inspected}{error}"
            )
