"""Serwis dodania crawla witryny do kolejki."""

from django.db import transaction

from apps.tracking.models import Project, ProjectOrigin
from apps.tracking.services import BaseService

from ..models import SeoCrawl
from .exceptions import CrawlOriginError


class EnqueueCrawlService(BaseService[SeoCrawl]):
    """Dodaje crawl witryny do kolejki komendy `crawl_seo`.

    Witryna może mieć najwyżej jeden oczekujący crawl: jeśli jest już w kolejce albo w trakcie,
    serwis zwraca istniejący zamiast dodawać kolejny.

    Attributes:
        project: Projekt witryny.
        origin: Origin witryny (musi być dozwolonym Originem aktywnego projektu).
        trigger: Źródło uruchomienia (panel albo harmonogram).
    """

    def __init__(self, project: Project, origin: str, *, trigger: str = SeoCrawl.Trigger.MANUAL) -> None:
        self.project = project
        self.origin = origin
        self.trigger = trigger

    def execute(self) -> SeoCrawl:
        """Zwraca oczekujący crawl witryny (nowy albo istniejący)."""
        if (
            not self.project.is_active
            or not ProjectOrigin.objects.filter(project=self.project, origin=self.origin).exists()
        ):
            raise CrawlOriginError("Witryna nie należy do aktywnego projektu.")
        with transaction.atomic():
            pending = (
                SeoCrawl.objects.pending().select_for_update().filter(project=self.project, origin=self.origin).first()
            )
            return pending or SeoCrawl.objects.create(project=self.project, origin=self.origin, trigger=self.trigger)
