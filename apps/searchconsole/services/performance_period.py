"""Serwis okresu raportu skuteczności."""

from dataclasses import dataclass
from datetime import date, timedelta

from django.db.models import Max

from apps.tracking.models import Project
from apps.tracking.services import BaseService

from ..models import PagePerformance


@dataclass(frozen=True)
class PerformancePeriod:
    """Okres raportu; oba krańce należą do okresu."""

    start: date
    end: date

    @property
    def days(self) -> int:
        """Liczba dni okresu."""
        return (self.end - self.start).days + 1

    def previous(self) -> PerformancePeriod:
        """Zwraca bezpośrednio poprzedzający okres tej samej długości."""
        length = timedelta(days=self.days)
        return PerformancePeriod(self.start - length, self.end - length)

    def dates(self) -> list[date]:
        """Zwraca wszystkie dni okresu."""
        return [self.start + timedelta(days=offset) for offset in range(self.days)]


class PerformancePeriodService(BaseService[PerformancePeriod | None]):
    """Wyznacza okres kończący się ostatnim dniem z danymi Google (są opóźnione o 2-3 dni).

    Attributes:
        project: Projekt.
        days: Długość okresu w dniach.
    """

    def __init__(self, project: Project, days: int) -> None:
        self.project = project
        self.days = days

    def execute(self) -> PerformancePeriod | None:
        """Zwraca okres albo None, gdy projekt nie ma jeszcze danych."""
        end = PagePerformance.objects.filter(property__project=self.project).aggregate(last=Max("date"))["last"]
        return PerformancePeriod(end - timedelta(days=self.days - 1), end) if end else None
