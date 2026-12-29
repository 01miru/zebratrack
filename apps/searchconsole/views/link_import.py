"""Widok importu pliku CSV z raportu Linki."""

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.http import HttpRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views import View

from apps.tracking.models import Project

from ..forms import LinkImportForm
from ..services import ImportLinksService, LinkImportError


class LinkImportView(PermissionRequiredMixin, View):
    """Importuje plik i wraca na stronę linków (POST, wzorzec PRG)."""

    http_method_names = ["post"]
    permission_required = "searchconsole.add_linkimport"

    def post(self, request: HttpRequest, project_id: int) -> HttpResponseRedirect:
        """Importuje plik i ustawia komunikat."""
        project = get_object_or_404(Project, pk=project_id)
        form = LinkImportForm(project, request.POST, request.FILES)
        if form.is_valid():
            self.run_import(request, form)
        else:
            for errors in form.errors.values():
                messages.error(request, " ".join(str(error) for error in errors))
        return HttpResponseRedirect(f"{reverse('searchconsole:links')}?project={project.pk}")

    def run_import(self, request: HttpRequest, form: LinkImportForm) -> None:
        """Wywołuje serwis z danymi poprawnego formularza."""
        data = form.cleaned_data
        try:
            saved = ImportLinksService.call(data["property"], data["kind"], data["file"].read())
        except LinkImportError as exc:
            messages.error(request, str(exc))
        else:
            skipped = f", pominięto: {saved.skipped_count}" if saved.skipped_count else ""
            messages.success(
                request, f"{saved.get_kind_display()} - zaimportowano wierszy: {saved.row_count}{skipped}."
            )
