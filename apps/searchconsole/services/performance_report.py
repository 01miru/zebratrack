"""Serwis raportu skuteczności projektu w wyszukiwarce Google."""

from dataclasses import dataclass, field
from datetime import date

from django.db.models import Q, QuerySet, Sum

from apps.tracking.models import Project
from apps.tracking.services import BaseService

from ..models import DailyPerformance, PagePerformance, QueryPerformance, SearchConsoleProperty
from .performance_metrics import Metrics, MetricsService
from .performance_period import PerformancePeriod, PerformancePeriodService
from .performance_top import PerformanceRow, TopPerformanceService


@dataclass
class PerformanceReport:
    """Raport skuteczności.

    Attributes:
        project: Projekt.
        page: Adres strony, do której zawężono raport (pusty: cały projekt).
        period: Okres raportu (None, gdy projekt nie ma jeszcze danych).
        summary: Wyniki okresu.
        previous: Wyniki poprzedniego okresu (None, gdy jego danych jeszcze nie pobrano).
        daily: Kliknięcia i wyświetlenia każdego dnia okresu.
        queries: Najważniejsze frazy.
        pages: Najważniejsze strony (puste w raporcie jednej strony).
    """

    project: Project
    page: str = ""
    period: PerformancePeriod | None = None
    summary: Metrics = field(default_factory=Metrics)
    previous: Metrics | None = None
    daily: list[tuple[date, int, int]] = field(default_factory=list)
    queries: list[PerformanceRow] = field(default_factory=list)
    pages: list[PerformanceRow] = field(default_factory=list)


class PerformanceReportService(BaseService[PerformanceReport]):
    """Buduje raport z zapisanych statystyk, bez zapytań do Google.

    Sumy i wykres liczone są ze statystyk stron, bo statystyki fraz nie zawierają fraz ukrywanych przez Google.

    Attributes:
        project: Projekt.
        days: Długość okresu w dniach.
        page: Opcjonalny adres strony, do której zawęzić raport.
    """

    def __init__(self, project: Project, days: int, page: str = "") -> None:
        self.project = project
        self.days = days
        self.page = page

    def execute(self) -> PerformanceReport:
        """Zwraca raport (bez wyników, gdy projekt nie ma jeszcze danych)."""
        report = PerformanceReport(self.project, self.page)
        period = report.period = PerformancePeriodService.call(self.project, self.days)
        if period is None:
            return report
        before = period.previous() if self.has_data_since(period.previous().start) else None
        pages, pages_before = self.rows(PagePerformance, period), before and self.rows(PagePerformance, before)
        queries, queries_before = self.rows(QueryPerformance, period), before and self.rows(QueryPerformance, before)
        report.summary = MetricsService.call(pages)
        report.previous = None if pages_before is None else MetricsService.call(pages_before)
        report.daily = self.daily(pages, period)
        report.queries = TopPerformanceService.call("query", queries, queries_before)
        if not self.page:
            report.pages = TopPerformanceService.call("page", pages, pages_before)
        return report

    def has_data_since(self, day: date) -> bool:
        """Sprawdza, czy każda usługa pobierająca dane projektu ma już historię od podanego dnia."""
        unfinished = Q(synced_from=None) | Q(synced_from__gt=day)
        properties = SearchConsoleProperty.objects.filter(project=self.project).exclude(synced_origins=[])
        return not properties.filter(unfinished).exists()

    def rows(self, model: type[DailyPerformance], period: PerformancePeriod) -> QuerySet:
        """Zwraca statystyki projektu (albo jednej strony) z okresu."""
        rows = model._default_manager.filter(
            property__project=self.project, date__gte=period.start, date__lte=period.end
        )
        return rows.filter(page=self.page) if self.page else rows

    def daily(self, pages: QuerySet, period: PerformancePeriod) -> list[tuple[date, int, int]]:
        """Zwraca kliknięcia i wyświetlenia dzień po dniu (zera dla dni bez danych)."""
        sums = {
            day: (clicks, impressions)
            for day, clicks, impressions in pages.order_by()
            .values("date")
            .annotate(total_clicks=Sum("clicks"), total_impressions=Sum("impressions"))
            .values_list("date", "total_clicks", "total_impressions")
        }
        return [(day, *sums.get(day, (0, 0))) for day in period.dates()]
