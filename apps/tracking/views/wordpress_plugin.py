"""Widok panelu zwracający ZIP wtyczki WordPress skonfigurowanej dla projektu."""

from django.contrib.admin import ModelAdmin
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpRequest, HttpResponse
from django.views import View

from ..helpers import bot_endpoint, public_base_url
from ..services import ProjectAccessError, WordPressPluginService


class WordPressPluginView(View):
    """Zwraca archiwum wtyczki do instalacji w WordPressie (Wtyczki → Dodaj nową → Wyślij wtyczkę na serwer).

    Rejestrowany w `ProjectAdmin.get_urls` przez `admin_site.admin_view`, który wymaga zalogowania do panelu.
    Archiwum zawiera klucz serwerowy, więc wymaga też uprawnień do podglądu projektu.
    """

    http_method_names = ["get"]
    model_admin: ModelAdmin | None = None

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
            archive = WordPressPluginService.call(project.pk, bot_endpoint(public_base_url(request)))
        except ProjectAccessError as exc:
            raise Http404(str(exc)) from exc

        result = HttpResponse(archive.content, content_type="application/zip")
        result["Content-Disposition"] = f'attachment; filename="{archive.filename}"'
        return result
