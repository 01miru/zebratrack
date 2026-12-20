"""Funkcje pomocnicze aplikacji tracking."""

from django.http import HttpResponse, JsonResponse
from django.utils.cache import patch_vary_headers

from .validation import identifier


def response(data=None, *, status=200, origin=""):
    """Buduje odpowiedź z nagłówkami cache i CORS."""
    result = HttpResponse(status=204) if status == 204 else JsonResponse(data, status=status)
    result["Cache-Control"] = "no-store"
    patch_vary_headers(result, ["Origin"])
    if origin:
        result["Access-Control-Allow-Origin"] = origin
        result["Access-Control-Allow-Methods"] = "POST, OPTIONS"
        result["Access-Control-Allow-Headers"] = "Content-Type"
    return result


def error(message, status, origin=""):
    """Buduje odpowiedź błędu w formacie JSON."""
    return response({"ok": False, "error": message}, status=status, origin=origin)


def identifying(data):
    """Zwraca identyfikatory odwiedzającego i sesji reklamowej."""
    return {
        "ad_session_id": identifier(data, "ad_session_id"),
        "visitor_id": identifier(data, "visitor_id"),
    }
