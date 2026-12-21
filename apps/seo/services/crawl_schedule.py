"""Serwis harmonogramu cyklicznych crawli."""

from datetime import datetime, timedelta

from django.conf import settings
from django.db.models import Max
from django.utils import timezone

from apps.tracking.models import ProjectOrigin
from apps.tracking.services import BaseService

from ..models import SeoCrawl
from .crawl_enqueue import EnqueueCrawlService


class ScheduleCrawlsService(BaseService[list[SeoCrawl]]):
    """Dodaje do kolejki ponowne crawle witryn, których ostatni crawl skończył się dawniej niż `interval`.

    Harmonogram obejmuje tylko witryny, dla których audyt uruchomiono już kiedyś ręcznie (włączenie audytu
    to pierwsze kliknięcie w panelu), aktywnych projektów i wciąż dozwolone w projekcie.

    Attributes:
        now: Bieżący czas (parametr dla testów).
        interval: Odstęp między crawlami (domyślnie SEO_CRAWL_INTERVAL_DAYS).
    """

    def __init__(self, *, now: datetime | None = None, interval: timedelta | None = None) -> None:
        self.now = now or timezone.now()
        self.interval = interval or timedelta(days=settings.SEO_CRAWL_INTERVAL_DAYS)

    def execute(self) -> list[SeoCrawl]:
        """Dodaje należne crawle do kolejki i zwraca je."""
        busy = set(SeoCrawl.objects.pending().values_list("project_id", "origin"))
        last = (
            SeoCrawl.objects.filter(status__in=[SeoCrawl.Status.FINISHED, SeoCrawl.Status.FAILED])
            .values_list("project_id", "origin")
            .annotate(last=Max("finished_at"))
            .order_by()
        )
        due = {(project_id, origin) for project_id, origin, at in last if at and self.now - at >= self.interval}
        allowed = ProjectOrigin.objects.filter(project__is_active=True).select_related("project")
        return [
            EnqueueCrawlService.call(item.project, item.origin, trigger=SeoCrawl.Trigger.SCHEDULED)
            for item in allowed
            if (item.project_id, item.origin) in due - busy
        ]
