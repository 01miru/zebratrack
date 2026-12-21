"""Widok uruchomienia audytu (crawla) witryny z panelu."""

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.http import HttpRequest, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views import View

from apps.tracking.models import Project

from ..services import CrawlOriginError, EnqueueCrawlService


class CrawlRequestView(PermissionRequiredMixin, View):
    """Dodaje crawl witryny do kolejki i wraca na stronę audytu (POST, wzorzec PRG).

    Crawl wykona komenda `crawl_seo` uruchamiana z crona; pierwszy ręczny crawl włącza też
    cykliczne crawle witryny.
    """

    http_method_names = ["post"]
    permission_required = "seo.add_seocrawl"

    def post(self, request: HttpRequest) -> HttpResponseRedirect:
        """Dodaje crawl do kolejki i ustawia komunikat."""
        project = get_object_or_404(Project, pk=request.POST.get("project") or 0)
        origin = request.POST.get("origin", "")
        try:
            crawl = EnqueueCrawlService.call(project, origin)
        except CrawlOriginError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, f"Audyt {crawl.origin} jest w kolejce - wyniki pojawią się po crawlu.")
        return HttpResponseRedirect(f"{reverse('seo_panel:audit')}?project={project.pk}")
