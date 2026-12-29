"""Serwis rankingu fraz albo stron."""

from dataclasses import dataclass

from django.db.models import QuerySet

from apps.tracking.services import BaseService

from .performance_metrics import METRIC_SUMS, Metrics

TOP_LIMIT = 50


@dataclass(frozen=True)
class PerformanceRow:
    """Fraza albo strona z wynikami okresu i poprzedniego okresu.

    `previous` to None, gdy pozycji nie było w poprzednim okresie albo nie ma z czym porównywać.
    """

    key: str
    current: Metrics
    previous: Metrics | None


class TopPerformanceService(BaseService[list[PerformanceRow]]):
    """Zwraca frazy albo strony z największą liczbą kliknięć, a przy równych - wyświetleń.

    Attributes:
        field: Pole grupowania: `query` albo `page`.
        current: Statystyki okresu.
        previous: Statystyki poprzedniego okresu (None, gdy nie ma pełnych danych).
        limit: Liczba pozycji.
    """

    def __init__(self, field: str, current: QuerySet, previous: QuerySet | None, limit: int = TOP_LIMIT) -> None:
        self.field = field
        self.current = current
        self.previous = previous
        self.limit = limit

    def execute(self) -> list[PerformanceRow]:
        """Zwraca ranking."""
        ranking = self.grouped(self.current).order_by("-total_clicks", "-total_impressions", self.field)
        top = {row[self.field]: Metrics.from_sums(row) for row in ranking[: self.limit]}
        before: dict[str, Metrics] = {}
        if self.previous is not None:
            rows = self.grouped(self.previous.filter(**{f"{self.field}__in": list(top)})).order_by()
            before = {row[self.field]: Metrics.from_sums(row) for row in rows}
        return [PerformanceRow(key, metrics, before.get(key)) for key, metrics in top.items()]

    def grouped(self, rows: QuerySet) -> QuerySet:
        """Sumuje statystyki według pola."""
        return rows.values(self.field).annotate(**METRIC_SUMS)
