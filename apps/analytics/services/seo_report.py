"""Pełny raport SEO dla projektu."""

from dataclasses import dataclass
from datetime import datetime

from apps.tracking.models import Project
from apps.tracking.services import BaseService

from .ai_bots import AiBots, AiBotsService
from .conversions import ConversionsByChannelService, ConversionsReport
from .landing_pages import LandingPage, LandingPagesService
from .period import PeriodService, ReportPeriod
from .sessions import SessionEntriesService
from .sources import TrafficSources, TrafficSourcesService
from .summary import TrafficSummary, TrafficSummaryService
from .title_audit import TitleAudit, TitleAuditService
from .trend import TrafficTrend, TrafficTrendService


@dataclass(frozen=True)
class SeoReport:
    """Wszystkie sekcje raportu SEO."""

    project: Project
    period: ReportPeriod
    summary: TrafficSummary
    previous_summary: TrafficSummary
    trend: TrafficTrend
    landing_pages: list[LandingPage]
    sources: TrafficSources
    titles: TitleAudit
    conversions: ConversionsReport
    ai_bots: AiBots


class SeoReportService(BaseService[SeoReport]):
    """Składa raport SEO dla ostatnich `days` dni i porównuje KPI z poprzednim okresem."""

    def __init__(self, project: Project, days: int, now: datetime | None = None) -> None:
        self.project = project
        self.days = days
        self.now = now

    def execute(self) -> SeoReport:
        """Zwraca raport."""
        period = PeriodService.call(self.days, self.now)
        sessions = SessionEntriesService.call(self.project, period)
        conversions = ConversionsByChannelService.call(self.project, period, sessions)
        return SeoReport(
            project=self.project,
            period=period,
            summary=TrafficSummaryService.call(self.project, period, sessions, conversions),
            previous_summary=self.summary(period.previous()),
            trend=TrafficTrendService.call(period, sessions),
            landing_pages=LandingPagesService.call(sessions, conversions.converting_sessions),
            sources=TrafficSourcesService.call(sessions),
            titles=TitleAuditService.call(self.project, period),
            conversions=conversions,
            ai_bots=AiBotsService.call(self.project, period),
        )

    def summary(self, period: ReportPeriod) -> TrafficSummary:
        """Liczy KPI dla innego okresu (do porównania)."""
        sessions = SessionEntriesService.call(self.project, period)
        conversions = ConversionsByChannelService.call(self.project, period, sessions)
        return TrafficSummaryService.call(self.project, period, sessions, conversions)
