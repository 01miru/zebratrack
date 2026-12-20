"""Bazowy widok publicznych kolektorów."""

from typing import Any

from django.conf import settings
from django.core.exceptions import SuspiciousOperation
from django.db import models
from django.http import HttpRequest, HttpResponse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from ..helpers import error, response
from ..models import ProjectOrigin
from ..validation import InputError, clean_url, identifier, integer, normalize_origin, string


@method_decorator(csrf_exempt, name="dispatch")
class CollectorView(View):
    """Bazowy widok publicznych, niezależnych od cookies endpointów (tylko one są zwolnione z CSRF).

    Podklasy implementują wyłącznie `save`; walidacja Origin, metody, typu
    i rozmiaru żądania oraz projektu jest wspólna.
    """

    def save(self, data: Any, common: dict[str, Any]) -> models.Model:
        """Zapisuje zdarzenie i zwraca utworzony rekord."""
        raise NotImplementedError

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        """Obsługuje OPTIONS i POST po sprawdzeniu Origin."""
        raw_origin = request.headers.get("Origin", "")
        try:
            origin = normalize_origin(raw_origin)
            # Browser Origin is already canonical, use it verbatim in ACAO.
            if origin != raw_origin:
                raise InputError("Nieprawidłowy Origin.")
        except InputError:
            return error("Wymagany poprawny nagłówek Origin.", 403)

        if request.method == "OPTIONS":
            return self.preflight(origin)
        if request.method != "POST":
            result = error("Dozwolone metody: POST, OPTIONS.", 405)
            result["Allow"] = "POST, OPTIONS"
            return result
        return self.collect(request, origin)

    def preflight(self, origin: str) -> HttpResponse:
        """Odpowiada na żądanie CORS preflight."""
        if not ProjectOrigin.objects.filter(origin=origin, project__is_active=True).exists():
            return error("Origin niedozwolony.", 403)
        return response(status=204, origin=origin)

    def collect(self, request: HttpRequest, origin: str) -> HttpResponse:
        """Waliduje żądanie POST i zapisuje zdarzenie."""
        if request.content_type != "application/x-www-form-urlencoded":
            return error("Wymagany application/x-www-form-urlencoded.", 415)
        try:
            data, pid = self.parse_body(request)
        except SuspiciousOperation:
            return error("Żądanie przekracza limity.", 413)
        except RequestTooLargeError:
            return error("Zbyt duże żądanie.", 413)
        except InputError, ValueError:
            return error("Nieprawidłowe dane żądania.", 400)

        allowed = (
            ProjectOrigin.objects.select_related("project")
            .filter(project_id=pid, project__is_active=True, origin=origin)
            .first()
        )
        if allowed is None:
            return error("Nieznany lub nieaktywny projekt / niedozwolony Origin.", 403)

        try:
            url, page_origin = clean_url(string(data, "url", 4096, True), required=True)
            if page_origin != origin:
                return error("Origin nie odpowiada URL strony.", 403, origin)
            common = {
                "project": allowed.project,
                "origin": origin,
                "url": url,
                "session_id": identifier(data, "session_id", required=True),
            }
            obj = self.save(data, common)
        except InputError as exc:
            return error(str(exc), 400, origin)
        return response({"ok": True, "id": obj.pk}, status=201, origin=origin)

    def parse_body(self, request: HttpRequest) -> tuple[Any, int]:
        """Sprawdza rozmiar i pola formularza, zwraca dane oraz id projektu."""
        content_length = request.META.get("CONTENT_LENGTH")
        if content_length and int(content_length) > settings.ZEBRATRACK_MAX_BODY:
            raise RequestTooLargeError
        if len(request.body) > settings.ZEBRATRACK_MAX_BODY:
            raise RequestTooLargeError
        data = request.POST
        if any(len(values) != 1 for _, values in data.lists()):
            raise InputError("Powtórzone pola formularza.")
        pid = integer(string(data, "project_id", 19, True), "project_id", 1, 2**63 - 1)
        return data, pid


class RequestTooLargeError(Exception):
    """Treść żądania przekracza ZEBRATRACK_MAX_BODY."""
