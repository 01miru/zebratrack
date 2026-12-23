"""Raport dla klienta na podstawie tych samych danych co panele analizy i audytu SEO."""

from apps.seo.services import SeoAuditReportService
from apps.tracking.models import Project
from apps.tracking.services import BaseService

from ..pdf import ReportPdf
from .seo_report import SeoReportService


class SeoPdfService(BaseService[bytes]):
    """Łączy statystyki za wybrany okres z aktualnym stanem audytu."""

    def __init__(self, project: Project, days: int) -> None:
        self.project = project
        self.days = days

    def execute(self) -> bytes:
        """Generuje dokument dla jednego projektu."""
        report = SeoReportService.call(self.project, self.days)
        audit = SeoAuditReportService.call(self.project)
        return ReportPdf(report, audit).render()
