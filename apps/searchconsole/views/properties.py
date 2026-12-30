"""Widok integracji projektu z Google Search Console."""

from typing import Any

from django.views.generic import TemplateView
from unfold.views import UnfoldSiteViewMixin

from apps.seo.forms import ProjectFilterForm

from ..helpers import linked_rows
from ..services import ProjectPropertiesService


class PropertiesView(UnfoldSiteViewMixin, TemplateView):  # pyright: ignore[reportGeneralTypeIssues]  # rozbieżne stuby View w unfold i Django
    """Usługi Search Console podpięte do wybranego projektu i dostępne do podpięcia."""

    title = "Search Console"
    permission_required = "searchconsole.view_searchconsoleproperty"
    template_name = "searchconsole/properties.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        """Dołącza wybrany projekt i stan jego integracji."""
        context = super().get_context_data(**kwargs)
        project = ProjectFilterForm(self.request.GET).resolve()
        context["form"] = ProjectFilterForm(initial={"project": project})
        if project is not None:
            report = ProjectPropertiesService.call(project)
            context["report"] = report
            context["linked"] = linked_rows(report)
        return context
