"""Bazowy widok publicznych kolektorów."""

from typing import Any

from django.conf import settings
from django.core.exceptions import SuspiciousOperation
from django.http import HttpRequest, HttpResponse, QueryDict
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from ..helpers import error, response
from ..services import (
    CollectorService,
    MalformedRequestError,
    OriginMismatchError,
    PreflightService,
    ProjectAccessError,
)
from ..validation import InputError, normalize_origin

# Mapowanie błędów serwisu na (status HTTP, czy dołączyć nagłówki CORS).
# Błędy sprzed autoryzacji projektu nie ujawniają odpowiedzi obcym Originom.
SERVICE_ERRORS: dict[type[Exception], tuple[int, bool]] = {
    MalformedRequestError: (400, False),
    ProjectAccessError: (403, False),
    OriginMismatchError: (403, True),
    InputError: (400, True),
}


@method_decorator(csrf_exempt, name="dispatch")
class CollectorView(View):
    """Bazowy widok publicznych, niezależnych od cookies endpointów (tylko one są zwolnione z CSRF).

    Widok odpowiada wyłącznie za warstwę HTTP (Origin, metoda, typ i rozmiar żądania);
    logikę biznesową wykonuje `service_class`. Podklasy ustawiają tylko `service_class`.
    """

    service_class: type[CollectorService]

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
        try:
            PreflightService.call(origin)
        except ProjectAccessError as exc:
            return error(str(exc), 403)
        return response(status=204, origin=origin)

    def collect(self, request: HttpRequest, origin: str) -> HttpResponse:
        """Odczytuje formularz i przekazuje go do serwisu."""
        if request.content_type != "application/x-www-form-urlencoded":
            return error("Wymagany application/x-www-form-urlencoded.", 415)
        try:
            data = self.read_form(request)
        except SuspiciousOperation:
            return error("Żądanie przekracza limity.", 413)
        except RequestTooLargeError:
            return error("Zbyt duże żądanie.", 413)
        except ValueError:
            return error("Nieprawidłowe dane żądania.", 400)

        try:
            obj = self.service_class.call(data, origin)
        except tuple(SERVICE_ERRORS) as exc:
            status, cors = next(v for k, v in SERVICE_ERRORS.items() if isinstance(exc, k))
            return error(str(exc), status, origin if cors else "")
        return response({"ok": True, "id": obj.pk}, status=201, origin=origin)

    def read_form(self, request: HttpRequest) -> QueryDict:
        """Sprawdza rozmiar treści i zwraca dane formularza."""
        content_length = request.META.get("CONTENT_LENGTH")
        if content_length and int(content_length) > settings.ZEBRATRACK_MAX_BODY:
            raise RequestTooLargeError
        if len(request.body) > settings.ZEBRATRACK_MAX_BODY:
            raise RequestTooLargeError
        return request.POST


class RequestTooLargeError(Exception):
    """Treść żądania przekracza ZEBRATRACK_MAX_BODY."""
