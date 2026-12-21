"""Serwis wykonania (albo kontynuacji) crawla."""

import logging

from django.utils import timezone

from apps.tracking.services import BaseService

from ..models import SeoCrawl
from .crawl_discover import DiscoverPagesService
from .crawl_finish import FinishCrawlService
from .crawl_pages import CrawlPagesService
from .exceptions import CrawlError

logger = logging.getLogger(__name__)


class RunCrawlService(BaseService[SeoCrawl]):
    """Prowadzi crawl przez etapy: odczyt mapy witryny, pobieranie stron, zakończenie.

    Każdy etap zapisuje postęp, więc crawl przerwany limitem czasu zostaje w stanie `running` i następne
    uruchomienie komendy kontynuuje go od miejsca przerwania. Błąd crawla (np. brak mapy witryny)
    kończy go stanem `failed` z komunikatem dla panelu. Nieoczekiwany wyjątek także kończy crawl stanem
    `failed` (i trafia do logu), bo crawl pozostawiony w stanie `running` blokowałby całą kolejkę.

    Attributes:
        crawl: Crawl w stanie `running` (z NextCrawlService).
        deadline: Chwila (`time.monotonic()`), po której przerywamy pobieranie stron.
    """

    def __init__(self, crawl: SeoCrawl, *, deadline: float) -> None:
        self.crawl = crawl
        self.deadline = deadline

    def execute(self) -> SeoCrawl:
        """Wykonuje kolejne etapy crawla i zwraca go z aktualnym stanem."""
        try:
            if not self.crawl.discovered:
                DiscoverPagesService.call(self.crawl)
            done = CrawlPagesService.call(self.crawl, deadline=self.deadline)
            # Licznik pobranych stron rośnie w bazie (F()), więc odświeżamy go przed zapisem i zwróceniem crawla.
            self.crawl.refresh_from_db(fields=["pages_crawled"])
            if done:
                return FinishCrawlService.call(self.crawl)
        except CrawlError as exc:
            self.fail(str(exc))
        except Exception as exc:
            logger.exception("Crawl SEO %s (%s) przerwany nieoczekiwanym błędem", self.crawl.pk, self.crawl.origin)
            self.fail(f"Nieoczekiwany błąd crawla ({type(exc).__name__}).")
        return self.crawl

    def fail(self, message: str) -> None:
        """Kończy crawl stanem `failed` z komunikatem dla panelu."""
        self.crawl.status = SeoCrawl.Status.FAILED
        self.crawl.error = message[:500]
        self.crawl.finished_at = timezone.now()
        self.crawl.save(update_fields=["status", "error", "finished_at"])
