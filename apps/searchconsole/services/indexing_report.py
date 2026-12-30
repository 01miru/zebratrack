"""Serwis raportu indeksowania stron projektu."""

from dataclasses import dataclass, field
from datetime import datetime

from django.db.models import Count, Max, Q

from apps.seo.models import SeoPage
from apps.tracking.models import Project
from apps.tracking.services import BaseService


@dataclass(frozen=True)
class IndexingReason:
    """Stan podany przez Google i liczba stron, których dotyczy."""

    label: str
    is_indexed: bool
    pages: int


@dataclass
class IndexingReport:
    """Stan stron z map witryn projektu w indeksie Google.

    Attributes:
        project: Projekt.
        total: Strony w mapach witryn (z audytu SEO).
        indexed: Strony zindeksowane.
        not_indexed: Strony niezindeksowane.
        last_inspected: Chwila ostatniego sprawdzenia.
        reasons: Stany stron od najczęstszych, najpierw niezindeksowane.
    """

    project: Project
    total: int = 0
    indexed: int = 0
    not_indexed: int = 0
    last_inspected: datetime | None = None
    reasons: list[IndexingReason] = field(default_factory=list)

    @property
    def unknown(self) -> int:
        """Strony jeszcze niesprawdzone albo bez wyniku."""
        return self.total - self.indexed - self.not_indexed


class IndexingReportService(BaseService[IndexingReport]):
    """Podsumowuje zapisane wyniki sprawdzeń, bez zapytań do Google.

    Attributes:
        project: Projekt.
    """

    def __init__(self, project: Project) -> None:
        self.project = project

    def execute(self) -> IndexingReport:
        """Zwraca raport stron obecnych w mapach witryn."""
        pages = SeoPage.objects.active().filter(project=self.project)
        totals = pages.aggregate(
            total=Count("pk"),
            indexed=Count("pk", filter=Q(inspection__is_indexed=True)),
            not_indexed=Count("pk", filter=Q(inspection__is_indexed=False)),
            last_inspected=Max("inspection__inspected_at"),
        )
        groups = (
            pages.filter(inspection__is_indexed__isnull=False)
            .order_by()
            .values_list("inspection__coverage_state", "inspection__is_indexed")
            .annotate(pages=Count("pk"))
            .order_by("inspection__is_indexed", "-pages", "inspection__coverage_state")
        )
        return IndexingReport(self.project, **totals, reasons=[IndexingReason(*group) for group in groups])
