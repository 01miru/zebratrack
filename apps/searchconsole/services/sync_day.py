"""Serwis pobrania statystyk usługi z jednego dnia."""

from collections.abc import Iterable
from datetime import date

from django.db import transaction

from apps.tracking.services import BaseService

from .. import client
from ..matching import page_origin
from ..models import PagePerformance, QueryPerformance, SearchConsoleProperty
from .exceptions import PropertyRemovedError

BATCH_SIZE = 1000


class SyncDayService(BaseService[int]):
    """Pobiera z Google statystyki stron i fraz z jednego dnia i zastępuje nimi zapisane.

    Zapisywane są tylko strony podanych witryn. Dzień bez danych w Google (np. jeszcze
    nieopracowany) niczego nie zmienia.

    Attributes:
        linked: Podpięta usługa.
        day: Dzień według czasu pacyficznego.
        origins: Witryny, których strony zapisujemy.
    """

    def __init__(self, linked: SearchConsoleProperty, day: date, origins: Iterable[str]) -> None:
        self.linked = linked
        self.day = day
        self.origins = set(origins)

    def execute(self) -> int:
        """Zwraca liczbę zapisanych wierszy."""
        page_rows = client.search_analytics(self.linked.site_url, self.day, ["page"])
        if not page_rows:
            return 0
        query_rows = client.search_analytics(self.linked.site_url, self.day, ["page", "query"])
        pages = [PagePerformance(**self.values(row)) for row in page_rows if self.is_own(row)]
        queries = [
            QueryPerformance(**self.values(row), query=row.keys[1].replace("\x00", ""))
            for row in query_rows
            if self.is_own(row)
        ]
        self.replace(pages, queries)
        return len(pages) + len(queries)

    def is_own(self, row: client.AnalyticsRow) -> bool:
        """Sprawdza, czy strona należy do jednej z witryn."""
        return page_origin(row.keys[0]) in self.origins

    def values(self, row: client.AnalyticsRow) -> dict:
        """Zwraca wspólne pola obu modeli statystyk."""
        return {
            "property": self.linked,
            "date": self.day,
            "page": row.keys[0],
            "clicks": row.clicks,
            "impressions": row.impressions,
            "position": row.position,
        }

    @transaction.atomic
    def replace(self, pages: list[PagePerformance], queries: list[QueryPerformance]) -> None:
        """Zastępuje statystyki dnia; usługa mogła zostać w międzyczasie odpięta w panelu."""
        if not SearchConsoleProperty.objects.select_for_update().filter(pk=self.linked.pk).exists():
            raise PropertyRemovedError("Usługa została odpięta w trakcie synchronizacji.")
        PagePerformance.objects.filter(property=self.linked, date=self.day).delete()
        QueryPerformance.objects.filter(property=self.linked, date=self.day).delete()
        PagePerformance.objects.bulk_create(pages, batch_size=BATCH_SIZE)
        QueryPerformance.objects.bulk_create(queries, batch_size=BATCH_SIZE)
