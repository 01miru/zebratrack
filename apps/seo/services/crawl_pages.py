"""Serwis pobierania stron trwającego crawla."""

import logging
import time
from urllib.parse import urljoin

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.tracking.services import BaseService

from .. import crawler
from ..models import SeoCrawl, SeoPage
from ..rules import PAGE_RULES, Finding
from .issue_sync import IssueSyncService

logger = logging.getLogger(__name__)
PAGE_RULE_CODES = frozenset(rule.rule for rule in PAGE_RULES)
HTML_TYPES = frozenset({"text/html", "application/xhtml+xml"})
# Pola odczytywane z HTML; strona bez treści (błąd, przekierowanie) dostaje ich wartości domyślne.
CONTENT_FIELDS = tuple(crawler.PageData.__dataclass_fields__)
STRUCTURED_FIELDS = tuple(crawler.StructuredData.__dataclass_fields__)
PROCESSING_ERROR = "Błąd przetwarzania strony."


class CrawlPagesService(BaseService[bool]):
    """Pobiera kolejne strony crawla do upływu `deadline` i sprawdza je regułami stron.

    Strony są pobierane po kolei, z przerwą SEO_CRAWL_DELAY między żądaniami, żeby nie obciążać witryny.
    Postęp jest zapisywany po każdej stronie, więc przerwany crawl wznawia się od następnej. Strona, której
    nie udało się przetworzyć, jest pomijana (z błędem w `fetch_error`), żeby nie blokować crawla i kolejki.
    Zwraca True, gdy nie zostały strony do pobrania.

    Attributes:
        crawl: Trwający crawl z odczytaną mapą witryny.
        deadline: Chwila (`time.monotonic()`), po której serwis przerywa pracę.
    """

    def __init__(self, crawl: SeoCrawl, *, deadline: float) -> None:
        self.crawl = crawl
        self.deadline = deadline

    def execute(self) -> bool:
        """Pobiera strony i zwraca, czy crawl ma już wszystkie."""
        pending = SeoPage.objects.filter(last_crawl=self.crawl, fetch_state=SeoPage.FetchState.PENDING)
        for page in pending.order_by("pk").iterator():
            if time.monotonic() >= self.deadline:
                return False
            self.process_safely(page)
            if settings.SEO_CRAWL_DELAY:
                time.sleep(settings.SEO_CRAWL_DELAY)
        return not pending.exists()

    def process_safely(self, page: SeoPage) -> None:
        """Pobiera i przetwarza stronę, a gdy to się nie uda, oznacza ją jako pominiętą."""
        try:
            self.process(page, crawler.fetch(page.url))
        except Exception:
            logger.exception("Nie udało się przetworzyć strony %s", page.url)
            self.skip(page)

    def skip(self, page: SeoPage) -> None:
        """Oznacza stronę jako pobraną z błędem; jej dane i problemy z poprzedniego crawla zostają bez zmian."""
        SeoPage.objects.filter(pk=page.pk).update(
            fetch_state=SeoPage.FetchState.DONE, fetched_at=timezone.now(), fetch_error=PROCESSING_ERROR
        )
        SeoCrawl.objects.filter(pk=self.crawl.pk).update(pages_crawled=F("pages_crawled") + 1)

    def process(self, page: SeoPage, result: crawler.FetchResult) -> None:
        """Zapisuje wynik pobrania strony i uzgadnia jej problemy."""
        self.apply(page, result)
        with transaction.atomic():
            page.save()
            IssueSyncService.call(page_ids=[page.pk], rules=PAGE_RULE_CODES, findings={page.pk: self.check(page)})
            SeoCrawl.objects.filter(pk=self.crawl.pk).update(pages_crawled=F("pages_crawled") + 1)

    def apply(self, page: SeoPage, result: crawler.FetchResult) -> None:
        """Przepisuje na stronę kod odpowiedzi i dane z HTML (dla HTML pobranego z kodem 200)."""
        page.fetch_state = SeoPage.FetchState.DONE
        page.fetched_at = timezone.now()
        page.status_code = result.status
        page.fetch_error = result.error[:200]
        page.redirect_to = urljoin(page.url, result.location)[:2048] if result.location else ""
        page.is_html = result.content_type in HTML_TYPES
        html = result.text if page.has_content else ""
        data = crawler.parse_page(html, page.url)
        structured = crawler.parse_structured_data(html, truncated=page.has_content and result.truncated)
        for field in CONTENT_FIELDS:
            setattr(page, field, getattr(data, field))
        for field in STRUCTURED_FIELDS:
            setattr(page, field, getattr(structured, field))
        page.noindex = data.noindex or (page.has_content and crawler.robots_noindex(result.robots))

    def check(self, page: SeoPage) -> list[Finding]:
        """Zwraca problemy wykryte przez reguły stron."""
        return [finding for rule in PAGE_RULES if (finding := rule.check(page)) is not None]
