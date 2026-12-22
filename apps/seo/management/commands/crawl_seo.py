import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from ...crawler import load_parsers
from ...helpers import file_lock
from ...models import SeoCrawl
from ...services import NextCrawlService, RunCrawlService, ScheduleCrawlsService

DEFAULT_MAX_SECONDS = 240


class Command(BaseCommand):
    """Przetwarza kolejkę crawli audytu SEO przez ograniczony czas (do uruchamiania z crona).

    Przykład crona co 5 minut: `*/5 * * * * cd /app && uv run python manage.py crawl_seo --max-seconds 240`.
    Blokada pliku SEO_CRAWL_LOCK_FILE sprawia, że kolejne uruchomienie, gdy poprzednie jeszcze trwa, od razu
    się kończy. Crawl niedokończony w limicie czasu jest kontynuowany przy następnym uruchomieniu.
    """

    help = "Dodaje należne crawle SEO do kolejki i przetwarza ją przez --max-seconds sekund."

    def add_arguments(self, parser):
        """Rejestruje argumenty komendy."""
        parser.add_argument(
            "--max-seconds",
            type=int,
            default=DEFAULT_MAX_SECONDS,
            help="Limit czasu pracy (ustaw krótszy niż odstęp crona).",
        )

    def handle(self, *args, **options):
        """Zakłada blokadę, planuje cykliczne crawle i przetwarza kolejkę do upływu limitu."""
        try:
            load_parsers()
        except ImportError as exc:
            raise CommandError(f"Brak pakietów crawla ({exc}). Zainstaluj zależności z requirements.txt.") from exc
        with file_lock(settings.SEO_CRAWL_LOCK_FILE) as acquired:
            if not acquired:
                self.stdout.write("crawl_seo już działa - pomijam to uruchomienie.")
                return
            deadline = time.monotonic() + options["max_seconds"]
            scheduled = ScheduleCrawlsService.call()
            if scheduled:
                self.stdout.write(f"Dodano do kolejki crawle cykliczne: {len(scheduled)}.")
            self.process(deadline)

    def process(self, deadline: float) -> None:
        """Przetwarza crawle po kolei, aż skończy się czas albo kolejka."""
        while time.monotonic() < deadline and (crawl := NextCrawlService.call()) is not None:
            crawl = RunCrawlService.call(crawl, deadline=deadline)
            self.stdout.write(
                f"{crawl.origin}: {crawl.get_status_display()} "
                f"({crawl.pages_crawled}/{crawl.pages_found} stron){f' - {crawl.error}' if crawl.error else ''}"
            )
            if crawl.status == SeoCrawl.Status.RUNNING:
                return
