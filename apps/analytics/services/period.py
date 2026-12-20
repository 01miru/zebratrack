"""Okres raportu."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from django.utils import timezone

from apps.tracking.services import BaseService


def local_midnight(day: date) -> datetime:
    """Zwraca północ danego dnia w lokalnej strefie czasowej."""
    return timezone.make_aware(datetime.combine(day, time.min))


@dataclass(frozen=True)
class ReportPeriod:
    """Półotwarty przedział czasu [start, end) obejmujący pełne dni w lokalnej strefie czasowej."""

    start: datetime
    end: datetime
    days: int

    def previous(self) -> ReportPeriod:
        """Zwraca poprzedni okres o tej samej długości."""
        start_date = timezone.localtime(self.start).date()
        start = local_midnight(start_date - timedelta(days=self.days))
        return ReportPeriod(start=start, end=self.start, days=self.days)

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
        end_date = timezone.localtime(self.now).date() + timedelta(days=1)
        return ReportPeriod(
            start=local_midnight(end_date - timedelta(days=self.days)),
            end=local_midnight(end_date),
            days=self.days,
        )
