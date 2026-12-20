"""Widok serwujący skrypt zebratrack.js projektu."""

from django.conf import settings
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseBase
from django.utils.cache import get_conditional_response
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.gzip import gzip_page

from ..helpers import public_base_url
from ..services import ProjectAccessError, TrackerScriptService


@method_decorator(gzip_page, name="dispatch")
class TrackerScriptView(View):
    """Zwraca zminifikowany skrypt z konfiguracją projektu, z cache przeglądarki i ETag."""

    http_method_names = ["get", "head"]

    def get(self, request: HttpRequest, project_id: int) -> HttpResponseBase:
        """Zwraca skrypt albo 304, gdy przeglądarka ma aktualną wersję."""
        try:
            script = TrackerScriptService.call(project_id, public_base_url(request))
        except ProjectAccessError as exc:
            raise Http404(str(exc)) from exc

        result = HttpResponse(script.content, content_type="application/javascript; charset=utf-8")
        result["ETag"] = f'"{script.etag}"'
        result["Cache-Control"] = f"public, max-age={settings.ZEBRATRACK_SCRIPT_MAX_AGE}"
        result["X-ZebraTrack-Version"] = script.version
        result["Cross-Origin-Resource-Policy"] = "cross-origin"
        return get_conditional_response(request, etag=result["ETag"], response=result)
