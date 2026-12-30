"""Widok raportu indeksowania stron projektu."""

from typing import Any

from django.views.generic import TemplateView
from unfold.views import UnfoldSiteViewMixin

from apps.seo.forms import ProjectFilterForm

from ..helpers import indexing_context
from ..services import IndexingReportService


class IndexingView(UnfoldSiteViewMixin, TemplateView):  # pyright: ignore[reportGeneralTypeIssues]  # rozbieżne stuby View w unfold i Django
    """Strony zindeksowane i niezindeksowane z podziałem na stany podane przez Google."""

    title = "Indeksowanie w Google"
    permission_required = "tracking.view_project"
    template_name = "searchconsole/indexing.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        """Dołącza wybrany projekt i jego raport."""
        context = super().get_context_data(**kwargs)
        project = ProjectFilterForm(self.request.GET).resolve()
        context["form"] = ProjectFilterForm(initial={"project": project})
        if project is not None:
            context.update(indexing_context(IndexingReportService.call(project)))
        return context
