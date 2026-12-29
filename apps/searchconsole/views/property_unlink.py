"""Widok odpięcia usługi Search Console od projektu."""

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.http import HttpRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.views import View

from ..helpers import properties_url
from ..models import SearchConsoleProperty
from ..services import UnlinkPropertyService


class PropertyUnlinkView(PermissionRequiredMixin, View):
    """Odpina usługę od projektu i wraca na stronę integracji (POST, wzorzec PRG)."""

    http_method_names = ["post"]
    permission_required = "searchconsole.delete_searchconsoleproperty"

    def post(self, request: HttpRequest, project_id: int, pk: int) -> HttpResponseRedirect:
        """Odpina usługę i ustawia komunikat."""
        linked = get_object_or_404(SearchConsoleProperty, pk=pk, project_id=project_id)
        UnlinkPropertyService.call(linked)
        messages.success(request, f"Usługa {linked.site_url} została odpięta.")
        return HttpResponseRedirect(properties_url(project_id))
