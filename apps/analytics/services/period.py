"""Okres raportu."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from django.utils import timezone

from apps.tracking.services import BaseService


@dataclass(frozen=True)
class ReportPeriod:
    """Półotwarty przedział czasu [start, end) obejmujący pełne dni w lokalnej strefie czasowej."""

    start: datetime
    end: datetime
    days: int

    def previous(self) -> ReportPeriod:
        """Zwraca poprzedni okres o tej samej długości."""
        return ReportPeriod(start=self.start - timedelta(days=self.days), end=self.start, days=self.days)

    def dates(self) -> list[date]:
        """Zwraca kolejne dni okresu (daty lokalne)."""
        first = timezone.localtime(self.start).date()
        return [first + timedelta(days=offset) for offset in range(self.days)]


class PeriodService(BaseService[ReportPeriod]):
    """Wyznacza okres ostatnich `days` dni, łącznie z dniem bieżącym."""

    def __init__(self, days: int, now: datetime | None = None) -> None:
        self.days = days
        self.now = now or timezone.now()

    def execute(self) -> ReportPeriod:
        """Zwraca okres kończący się o północy po dniu bieżącym."""
        today = timezone.localtime(self.now).date()
        end = timezone.make_aware(datetime.combine(today + timedelta(days=1), time.min))
        return ReportPeriod(start=end - timedelta(days=self.days), end=end, days=self.days)
