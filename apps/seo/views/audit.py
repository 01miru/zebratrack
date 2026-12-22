"""Widok podsumowania audytu SEO w panelu."""

from typing import Any

from django.views.generic import TemplateView
from unfold.views import UnfoldSiteViewMixin

from ..forms import ProjectFilterForm
from ..helpers import issues_url, rule_rows, site_rows, summary_cards
from ..services import SeoAuditReportService


class SeoAuditView(UnfoldSiteViewMixin, TemplateView):  # pyright: ignore[reportGeneralTypeIssues]  # rozbieżne stuby View w unfold i Django
    """Podsumowanie audytu SEO wybranego projektu: witryny ze stanem crawli, problemy według priorytetu i reguły."""

    title = "Audyt SEO"
    permission_required = "tracking.view_project"
    template_name = "seo/audit.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        """Dołącza wybrany projekt, raport i linki do list problemów."""
        context = super().get_context_data(**kwargs)
        project = ProjectFilterForm(self.request.GET).resolve()
        context["form"] = ProjectFilterForm(initial={"project": project})
        if project is not None:
            report = SeoAuditReportService.call(project)
            context["report"] = report
            context["issues_url"] = issues_url(project.pk)
            context["cards"] = summary_cards(report)
            context["sites"] = site_rows(report)
            context["rules"] = rule_rows(report)
            # Stuby bez wtyczki mypy nie znają modelu użytkownika projektu (`has_perm`).
            user = self.request.user
            context["can_crawl"] = user.has_perm("seo.add_seocrawl")  # pyright: ignore[reportAttributeAccessIssue]
        return context
