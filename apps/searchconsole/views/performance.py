"""Widok raportu skuteczności projektu w Google."""

from typing import Any

from django.views.generic import TemplateView
from unfold.views import UnfoldSiteViewMixin

from apps.analytics.forms import ReportFilterForm

from ..helpers import performance_context
from ..services import PerformanceReportService


class PerformanceView(UnfoldSiteViewMixin, TemplateView):  # pyright: ignore[reportGeneralTypeIssues]  # rozbieżne stuby View w unfold i Django
    """Kliknięcia, wyświetlenia, frazy i strony z Search Console; parametr `page` zawęża raport do strony."""

    title = "Skuteczność w Google"
    permission_required = "tracking.view_project"
    template_name = "searchconsole/performance.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        """Odczytuje filtr z parametrów GET i dołącza raport."""
        context = super().get_context_data(**kwargs)
        project, days = ReportFilterForm(self.request.GET).resolve()
        context["form"] = ReportFilterForm(initial={"project": project, "period": days})
        if project is not None:
            page = self.request.GET.get("page", "").replace("\x00", "")
            context.update(performance_context(PerformanceReportService.call(project, days, page)))
        return context
