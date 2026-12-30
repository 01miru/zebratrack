"""Widok podpięcia usługi Search Console do projektu."""

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.http import HttpRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.views import View

from apps.tracking.models import Project

from ..client import SearchConsoleError
from ..helpers import properties_url
from ..services import LinkPropertyService, PropertyLinkError


class PropertyLinkView(PermissionRequiredMixin, View):
    """Podpina usługę do projektu i wraca na stronę integracji (POST, wzorzec PRG)."""

    http_method_names = ["post"]
    permission_required = "searchconsole.add_searchconsoleproperty"

    def post(self, request: HttpRequest, project_id: int) -> HttpResponseRedirect:
        """Podpina usługę i ustawia komunikat."""
        project = get_object_or_404(Project, pk=project_id)
        try:
            linked = LinkPropertyService.call(project, request.POST.get("site_url", ""))
        except (PropertyLinkError, SearchConsoleError) as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, f"Usługa {linked.site_url} została podpięta do projektu „{project.name}”.")
        return HttpResponseRedirect(properties_url(project.pk))
