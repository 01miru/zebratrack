"""Serwis podsumowania audytu SEO projektu do panelu."""

from dataclasses import dataclass, field

from django.db.models import Count

from apps.tracking.models import Project
from apps.tracking.services import BaseService

from ..models import SeoCrawl, SeoIssue, SeoPage

SEVERITY_ORDER = {severity: index for index, severity in enumerate(SeoIssue.Severity.values)}


@dataclass(frozen=True)
class RuleSummary:
    """Liczba stron z otwartym problemem danej reguły."""

    rule: str
    label: str
    severity: str
    severity_label: str
    pages: int


@dataclass(frozen=True)
class SiteSummary:
    """Stan witryny projektu: liczba stron, ostatni zakończony crawl i najnowszy crawl (np. w kolejce)."""

    origin: str
    pages: int
    last_finished: SeoCrawl | None
    latest: SeoCrawl | None

    @property
    def pending(self) -> bool:
        """Czy crawl witryny czeka w kolejce albo trwa."""
        return self.latest is not None and self.latest.status in (SeoCrawl.Status.QUEUED, SeoCrawl.Status.RUNNING)


@dataclass
class SeoAuditReport:
    """Podsumowanie audytu: witryny, problemy według reguły i priorytetu."""

    project: Project
    sites: list[SiteSummary] = field(default_factory=list)
    rules: list[RuleSummary] = field(default_factory=list)
    by_severity: dict[str, int] = field(default_factory=dict)

    @property
    def pages(self) -> int:
        """Łączna liczba stron we wszystkich witrynach."""
        return sum(site.pages for site in self.sites)

    @property
    def audited(self) -> bool:
        """Czy choć jedna witryna ma zakończony crawl (bez niego brak problemów nic nie znaczy)."""
        return any(site.last_finished is not None for site in self.sites)

    @property
    def severities(self) -> list[tuple[str, int]]:
        """Liczba problemów według priorytetu jako pary (etykieta, liczba), od najwyższego."""
        return [(str(SeoIssue.Severity(severity).label), count) for severity, count in self.by_severity.items()]

    @property
    def issues(self) -> int:
        """Łączna liczba otwartych, niezignorowanych problemów."""
        return sum(self.by_severity.values())


class SeoAuditReportService(BaseService[SeoAuditReport]):
    """Zlicza otwarte, niezignorowane problemy stron obecnych w witrynach projektu.

    Attributes:
        project: Projekt, którego dotyczy podsumowanie.
    """

    def __init__(self, project: Project) -> None:
        self.project = project

    def execute(self) -> SeoAuditReport:
        """Zwraca podsumowanie audytu."""
        rules = self.rules()
        by_severity = dict.fromkeys(SeoIssue.Severity.values, 0)
        for summary in rules:
            by_severity[summary.severity] += summary.pages
        return SeoAuditReport(project=self.project, sites=self.sites(), rules=rules, by_severity=by_severity)

    def sites(self) -> list[SiteSummary]:
        """Zwraca dozwolone witryny projektu z liczbą stron i stanem crawli."""
        pages = dict(
            SeoPage.objects.active()
            .filter(project=self.project)
            .values_list("origin")
            .annotate(count=Count("pk"))
            .order_by()
        )
        crawls = SeoCrawl.objects.filter(project=self.project)
        finished = crawls.filter(status=SeoCrawl.Status.FINISHED).order_by("-finished_at")
        origins = sorted(self.project.origins.values_list("origin", flat=True))
        return [
            SiteSummary(
                origin=origin,
                pages=pages.get(origin, 0),
                last_finished=finished.filter(origin=origin).first(),
                latest=crawls.filter(origin=origin).order_by("-created_at").first(),
            )
            for origin in origins
        ]

    def rules(self) -> list[RuleSummary]:
        """Zwraca reguły z otwartymi problemami, od najwyższego priorytetu i największej liczby stron."""
        rows = (
            SeoIssue.objects.filter(
                page__project=self.project, page__is_removed=False, resolved_at__isnull=True, ignored=False
            )
            .values_list("rule", "severity")
            .annotate(count=Count("pk"))
            .order_by()
        )
        result = [
            RuleSummary(
                rule=rule,
                label=str(SeoIssue.Rule(rule).label),
                severity=severity,
                severity_label=str(SeoIssue.Severity(severity).label),
                pages=pages,
            )
            for rule, severity, pages in rows
        ]
        result.sort(key=lambda item: (SEVERITY_ORDER[item.severity], -item.pages, item.rule))
        return result
