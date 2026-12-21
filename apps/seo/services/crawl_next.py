"""Serwis pobrania następnego crawla z kolejki."""

from django.db import transaction
from django.utils import timezone

from apps.tracking.services import BaseService

from ..models import SeoCrawl


class NextCrawlService(BaseService[SeoCrawl | None]):
    """Zwraca crawl do przetworzenia i oznacza go jako trwający.

    Najpierw dokańcza crawle przerwane limitem czasu poprzedniego uruchomienia (`running`), potem bierze
    najstarszy z kolejki. Crawle nieaktywnych projektów są pomijane. Komenda działa pod blokadą, więc
    `running` zawsze oznacza crawl do kontynuacji, a nie przetwarzany równolegle.
    """

    def execute(self) -> SeoCrawl | None:
        """Zwraca następny crawl albo None, gdy kolejka jest pusta."""
        with transaction.atomic():
            crawl = (
                SeoCrawl.objects.pending()
                .select_for_update()
                .filter(project__is_active=True)
                .order_by("-status", "created_at")  # „running” przed „queued”
                .first()
            )
            if crawl is not None and crawl.status == SeoCrawl.Status.QUEUED:
                crawl.status = SeoCrawl.Status.RUNNING
                crawl.started_at = timezone.now()
                crawl.save(update_fields=["status", "started_at"])
        return crawl
