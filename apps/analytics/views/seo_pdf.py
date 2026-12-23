"""Pobieranie raportu z panelu analitycznego."""

from django.contrib.auth.mixins import PermissionRequiredMixin
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest
from django.utils import timezone
from django.utils.text import slugify
from django.views import View

from ..forms import ReportFilterForm
from ..services import SeoPdfService


class SeoPdfView(PermissionRequiredMixin, View):
    """Generuje PDF wyłącznie dla jawnie wybranego projektu i okresu."""

    permission_required = "tracking.view_project"

    def get(self, request: HttpRequest) -> HttpResponse:
        """Zwraca załącznik bez zapisywania raportu na dysku."""
        form = ReportFilterForm(request.GET)
        if not form.is_valid():
            return HttpResponseBadRequest("Wybierz prawidłowy projekt i okres raportu.")
        project = form.cleaned_data["project"]
        days = form.cleaned_data["period"]
        name = slugify(project.name)[:60] or "projekt"
        filename = f"zebratrack-{name}-{project.pk}-{timezone.localdate()}-{days}dni.pdf"
        return HttpResponse(
            SeoPdfService.call(project, days),
            content_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
