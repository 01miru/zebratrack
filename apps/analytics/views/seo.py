from typing import Any

from django.urls import reverse
from django.views.generic import TemplateView
from unfold.views import UnfoldSiteViewMixin

from ..forms import ReportFilterForm
from ..helpers import dashboard_context
from ..services import SeoReportService


class SeoDashboardView(UnfoldSiteViewMixin, TemplateView):  # pyright: ignore[reportGeneralTypeIssues]  # rozbieżne stuby View w unfold i Django
    """Dashboard SEO wybranego projektu w panelu admina."""

    title = "Analiza SEO"
    permission_required = "tracking.view_project"
    template_name = "analytics/seo_dashboard.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        """Odczytuje filtr z parametrów GET i dołącza raport do kontekstu."""
        context = super().get_context_data(**kwargs)
        project, days = ReportFilterForm(self.request.GET).resolve()
        context["form"] = ReportFilterForm(initial={"project": project, "period": days})
        if project is not None:
            context["pdf_attrs"] = {"formaction": reverse("analytics:seo_pdf")}
            context.update(dashboard_context(SeoReportService.call(project=project, days=days)))
        return context
