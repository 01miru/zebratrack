"""Widok linków projektu z Search Console."""

from typing import Any

from django.views.generic import TemplateView
from unfold.views import UnfoldSiteViewMixin

from apps.seo.forms import ProjectFilterForm

from ..forms import LinkImportForm
from ..helpers import link_sections
from ..models import SearchConsoleProperty
from ..services import LinkReportService


class LinksView(UnfoldSiteViewMixin, TemplateView):  # pyright: ignore[reportGeneralTypeIssues]  # rozbieżne stuby View w unfold i Django
    """Zaimportowane raporty Linki wybranego projektu i formularz importu."""

    title = "Linki z Google"
    permission_required = "tracking.view_project"
    template_name = "searchconsole/links.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        """Dołącza wybrany projekt, jego linki i formularz importu."""
        context = super().get_context_data(**kwargs)
        project = ProjectFilterForm(self.request.GET).resolve()
        context["form"] = ProjectFilterForm(initial={"project": project})
        if project is not None:
            context["project"] = project
            context["has_property"] = SearchConsoleProperty.objects.filter(project=project).exists()
            context["import_form"] = LinkImportForm(project)
            context["sections"] = link_sections(LinkReportService.call(project))
        return context
