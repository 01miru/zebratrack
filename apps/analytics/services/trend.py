"""Dzienny trend sesji w podziale na kanały."""

from collections import Counter
from dataclasses import dataclass
from datetime import date

from apps.tracking.services import BaseService

from ..channels import Channel
from .period import ReportPeriod
from .sessions import Sessions


@dataclass(frozen=True)
class TrafficTrend:
    """Liczba sesji dziennie dla każdego kanału z danymi."""

    days: list[date]
    series: dict[Channel, list[int]]


class TrafficTrendService(BaseService[TrafficTrend]):
    """Grupuje sesje po dniu wejścia i kanale."""

    def __init__(self, period: ReportPeriod, sessions: Sessions) -> None:
        self.period = period
        self.sessions = sessions

    def execute(self) -> TrafficTrend:
        """Zwraca serie w kolejności kanałów; dni bez sesji mają wartość 0."""
        counts = Counter((entry.channel, entry.day) for entry in self.sessions.values())
        present = {channel for channel, _ in counts}
        days = self.period.dates()
        series = {channel: [counts[(channel, day)] for day in days] for channel in Channel if channel in present}
        return TrafficTrend(days=days, series=series)
