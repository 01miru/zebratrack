"""Kluczowe wskaźniki ruchu."""

from dataclasses import dataclass

from apps.tracking.models import PageView, Project
from apps.tracking.services import BaseService

from ..channels import Channel
from .conversions import ConversionsReport
from .period import ReportPeriod
from .sessions import Sessions


def ratio(part: float, whole: float) -> float | None:
    """Zwraca iloraz lub None przy zerowym mianowniku."""
    return part / whole if whole else None


@dataclass(frozen=True)
class TrafficSummary:
    """KPI okresu."""

    pageviews: int
    sessions: int
    visitors: int
    organic_sessions: int
    ai_sessions: int
    bounced_sessions: int
    conversions: int
    converting_sessions: int

    @property
    def organic_share(self) -> float | None:
        """Udział sesji z wyszukiwarek."""
        return ratio(self.organic_sessions, self.sessions)

    @property
    def bounce_rate(self) -> float | None:
        """Odsetek sesji z jedną odsłoną."""
        return ratio(self.bounced_sessions, self.sessions)

    @property
    def pages_per_session(self) -> float | None:
        """Średnia liczba odsłon na sesję."""
        return ratio(self.pageviews, self.sessions)

    @property
    def conversion_rate(self) -> float | None:
        """Odsetek sesji z co najmniej jedną konwersją docelową."""
        return ratio(self.converting_sessions, self.sessions)


class TrafficSummaryService(BaseService[TrafficSummary]):
    """Liczy KPI okresu na podstawie sesji i konwersji."""

    def __init__(
        self, project: Project, period: ReportPeriod, sessions: Sessions, conversions: ConversionsReport
    ) -> None:
        self.project = project
        self.period = period
        self.sessions = sessions
        self.conversions = conversions

    def execute(self) -> TrafficSummary:
        """Zwraca KPI."""
        entries = self.sessions.values()
        return TrafficSummary(
            pageviews=sum(entry.pageviews for entry in entries),
            sessions=len(self.sessions),
            visitors=self.visitors(),
            organic_sessions=sum(entry.channel == Channel.ORGANIC for entry in entries),
            ai_sessions=sum(entry.channel == Channel.AI for entry in entries),
            bounced_sessions=sum(entry.bounced for entry in entries),
            conversions=self.conversions.goals,
            converting_sessions=len(self.conversions.converting_sessions),
        )

    def visitors(self) -> int:
        """Liczba odwiedzających z trwałym identyfikatorem (tryby bez identyfikatora są pomijane)."""
        return (
            PageView.objects.filter(
                project=self.project,
                event=PageView.Event.PAGEVIEW,
                received_at__gte=self.period.start,
                received_at__lt=self.period.end,
            )
            .exclude(visitor_id="")
            .values("visitor_id")
            .distinct()
            .count()
        )
