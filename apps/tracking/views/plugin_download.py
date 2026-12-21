"""Klasa bazowa widoków panelu zwracających ZIP wtyczki/modułu skonfigurowanego dla projektu."""

from django.contrib.admin import ModelAdmin
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpRequest, HttpResponse
from django.views import View

from ..helpers import bot_endpoint, public_base_url, script_url
from ..services import BaseService, PluginArchive, ProjectAccessError


class PluginDownloadView(View):
    """Zwraca archiwum ZIP zbudowane przez `service_class` (podklasa ustawia tylko serwis).

    Rejestrowany w `ProjectAdmin.get_urls` przez `admin_site.admin_view`, który wymaga zalogowania do panelu.
    Archiwum zawiera klucz serwerowy, więc wymaga też uprawnień do podglądu projektu.
    """

    http_method_names = ["get"]
    model_admin: ModelAdmin | None = None
    service_class: type[BaseService[PluginArchive]]

    def get(self, request: HttpRequest, object_id: str) -> HttpResponse:
        """Zwraca ZIP jako załącznik albo 404/403."""
        if self.model_admin is None:
            raise Http404
        project = self.model_admin.get_object(request, object_id)
        if project is None:
            raise Http404("Projekt nie istnieje.")
        if not self.model_admin.has_view_or_change_permission(request, project):
            raise PermissionDenied

        try:
            base_url = public_base_url(request)
            archive = self.service_class.call(
                project.pk, bot_endpoint(base_url), script_url(base_url, project.public_key)
            )
        except ProjectAccessError as exc:
            raise Http404(str(exc)) from exc

        result = HttpResponse(archive.content, content_type="application/zip")
        result["Content-Disposition"] = f'attachment; filename="{archive.filename}"'
        return result
