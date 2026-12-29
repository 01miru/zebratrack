"""Serwis sumowania dziennych statystyk wyszukiwania."""

from dataclasses import dataclass
from typing import Any

from django.db.models import F, FloatField, QuerySet, Sum

from apps.tracking.services import BaseService

# Średnia pozycja okresu to średnia dni ważona wyświetleniami, tak jak w Search Console.
METRIC_SUMS = {
    "total_clicks": Sum("clicks"),
    "total_impressions": Sum("impressions"),
    "weighted_position": Sum(F("position") * F("impressions"), output_field=FloatField()),
}


@dataclass(frozen=True)
class Metrics:
    """Wyniki w wyszukiwarce; CTR i pozycja to None, gdy nie było wyświetleń."""

    clicks: int = 0
    impressions: int = 0
    position: float | None = None

    @property
    def ctr(self) -> float | None:
        """Udział kliknięć w wyświetleniach."""
        return self.clicks / self.impressions if self.impressions else None

    @classmethod
    def from_sums(cls, sums: dict[str, Any]) -> Metrics:
        """Tworzy wyniki z wartości `METRIC_SUMS`."""
        impressions = sums["total_impressions"] or 0
        position = sums["weighted_position"] / impressions if impressions else None
        return cls(sums["total_clicks"] or 0, impressions, position)


class MetricsService(BaseService[Metrics]):
    """Sumuje statystyki z zapytania.

    Attributes:
        rows: Zapytanie o statystyki stron albo fraz.
    """

    def __init__(self, rows: QuerySet) -> None:
        self.rows = rows

    def execute(self) -> Metrics:
        """Zwraca łączne wyniki."""
        return Metrics.from_sums(self.rows.aggregate(**METRIC_SUMS))
