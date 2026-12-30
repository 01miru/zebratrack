"""Serwis sprawdzania stron w indeksie Google."""

import time
from datetime import timedelta

from django.db.models import F, Q, QuerySet
from django.utils import timezone

from apps.seo.models import SeoPage
from apps.tracking.services import BaseService

from .. import client
from ..models import SearchConsoleProperty, UrlInspection

# Google pozwala na 2000 sprawdzeń na dobę dla usługi; zapas zostaje na inne narzędzia.
DAILY_LIMIT = 1800
QUOTA_WINDOW = timedelta(days=1)
RECHECK_INTERVAL = timedelta(days=7)
MAX_FAILURES = 3
# Brak dostępu i limit zapytań dotyczą całej usługi, a nie jednego adresu.
PROPERTY_ERRORS = {401, 403, 429}


class InspectPagesService(BaseService[int]):
    """Sprawdza strony z map witryn usługi: najpierw nowe, potem sprawdzone najdawniej.

    Lista stron pochodzi z audytu SEO. Adres, którego Google nie potrafi sprawdzić, jest pomijany
    do kolejnego cyklu, żeby nie blokował pozostałych.

    Attributes:
        linked: Podpięta usługa.
        deadline: Chwila (`time.monotonic()`), po której nie sprawdzamy kolejnej strony.
    """

    def __init__(self, linked: SearchConsoleProperty, *, deadline: float) -> None:
        self.linked = linked
        self.deadline = deadline
        self.failures = 0

    def execute(self) -> int:
        """Zwraca liczbę sprawdzonych stron."""
        inspected = 0
        for page in self.due_pages():
            if time.monotonic() >= self.deadline:
                break
            inspected += self.inspect(page)
        if inspected and self.linked.last_error:
            self.linked.update_sync(last_error="")
        return inspected

    def due_pages(self) -> list[SeoPage]:
        """Zwraca strony do sprawdzenia w ramach dobowego limitu."""
        now = timezone.now()
        pages = SeoPage.objects.active().filter(project=self.linked.project, origin__in=self.linked.synced_origins)
        due = pages.filter(Q(inspection=None) | Q(inspection__inspected_at__lt=now - RECHECK_INTERVAL))
        return list(due.order_by(F("inspection__inspected_at").asc(nulls_first=True), "pk")[: self.quota(now)])

    def quota(self, now) -> int:
        """Zwraca liczbę sprawdzeń pozostałych w ostatniej dobie."""
        used: QuerySet = UrlInspection.objects.filter(
            page__project=self.linked.project,
            page__origin__in=self.linked.synced_origins,
            inspected_at__gte=now - QUOTA_WINDOW,
        )
        return max(DAILY_LIMIT - used.count(), 0)

    def inspect(self, page: SeoPage) -> bool:
        """Sprawdza stronę i zapisuje wynik; zwraca False, gdy Google nie podał wyniku."""
        try:
            result = client.inspect_url(self.linked.site_url, page.url)
        except client.NotConfiguredError:
            raise
        except client.SearchConsoleError as exc:
            self.failures += 1
            if exc.status in PROPERTY_ERRORS or self.failures >= MAX_FAILURES:
                raise
            UrlInspection.objects.update_or_create(page=page, defaults={"inspected_at": timezone.now()})
            return False
        self.failures = 0
        UrlInspection.objects.update_or_create(
            page=page,
            defaults={
                "is_indexed": result.is_indexed,
                "coverage_state": result.coverage_state[:255],
                "robots_txt_state": result.robots_txt_state[:64],
                "indexing_state": result.indexing_state[:64],
                "page_fetch_state": result.page_fetch_state[:64],
                "last_crawl_time": result.last_crawl_time,
                "google_canonical": result.google_canonical,
                "user_canonical": result.user_canonical,
                "inspected_at": timezone.now(),
            },
        )
        return True
