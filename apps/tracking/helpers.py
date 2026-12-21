"""Funkcje pomocnicze aplikacji tracking."""

import io
import zipfile
from pathlib import Path

from django.conf import settings
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.urls import reverse
from django.utils.cache import patch_vary_headers
from django.utils.html import escape

from .models import ProjectOrigin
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
        if status == 204:
            result["Access-Control-Max-Age"] = "86400"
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


def project_allowed(pid, origin):
    """Sprawdza, czy aktywny projekt `pid` dopuszcza dany Origin."""
    return ProjectOrigin.objects.filter(project_id=pid, project__is_active=True, origin=origin).exists()


def origin_allowed(origin):
    """Sprawdza, czy Origin należy do dowolnego aktywnego projektu (preflight CORS)."""
    return ProjectOrigin.objects.filter(origin=origin, project__is_active=True).exists()


def public_base_url(request: HttpRequest) -> str:
    """Zwraca publiczny adres backendu: ZEBRATRACK_PUBLIC_URL albo https:// i host żądania.

    Schemat jest zawsze https, bo zebratrack.js odrzuca inne adresy API (a za proxy TLS
    albo w DEBUG `request.scheme` bywa http).
    """
    return settings.ZEBRATRACK_PUBLIC_URL or f"https://{request.get_host()}"


def script_url(base_url: str, public_key: str) -> str:
    """Zwraca pełny adres skryptu zebratrack.js projektu (po kluczu publicznym, nie po ID)."""
    return base_url + reverse("tracking:script", args=[public_key])


def bot_endpoint(base_url: str) -> str:
    """Zwraca pełny adres endpointu zgłoszeń botów AI (dla wtyczki WordPress)."""
    return base_url + reverse("tracking:bot")


# Stub API trackera: przed załadowaniem skryptu (async) wywołania trafiają do kolejki window._ztq.
SCRIPT_STUB = (
    "<script>window._ztq=window._ztq||[];"
    '["Consent","Purchase","AddToCart"].forEach(function(n){var f="zebraTrack"+n;'
    "window[f]=window[f]||function(o){window._ztq.push([n.toLowerCase(),o])};});</script>"
)


def script_tag(url: str) -> str:
    """Zwraca kod instalacyjny (stub API + tag <script async>) jako zwykły tekst (szablon go escapuje)."""
    return f'{SCRIPT_STUB}\n<script async src="{escape(url)}"></script>'


# Plik z konfiguracją projektu, który wtyczka/moduł czyta, gdy nie ma innych ustawień.
CONFIG_FILENAME = "config.php"
# Pliki z katalogu źródłowego, których nie dołączamy do ZIP-a (dokumentacja dla deweloperów, lokalny config).
EXCLUDED_FILES = frozenset({CONFIG_FILENAME, "README.md"})


def php_string(value: str) -> str:
    """Zwraca wartość jako literał PHP w apostrofach."""
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def config_php(guard: str, endpoint: str, project_id: int, ingest_key: str, script_url: str) -> str:
    """Zwraca treść config.php z ustawieniami projektu; `guard` to stała platformy (ABSPATH, _PS_VERSION_)."""
    return (
        "<?php\n"
        "// Wygenerowane przez panel ZebraTrack. Zawiera klucz serwerowy: nie publikuj tego pliku.\n"
        f"if (!defined('{guard}')) {{\n    exit;\n}}\n\n"
        "return [\n"
        f"    'endpoint' => {php_string(endpoint)},\n"
        f"    'project_id' => {php_string(str(project_id))},\n"
        f"    'ingest_key' => {php_string(ingest_key)},\n"
        f"    'script_url' => {php_string(script_url)},\n"
        "];\n"
    )


def zip_plugin(plugin_dir: Path, slug: str, config: str) -> bytes:
    """Pakuje pliki `plugin_dir` (bez EXCLUDED_FILES) i wygenerowany config.php do katalogu `slug` w ZIP-ie."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(plugin_dir.iterdir()):
            if path.is_file() and path.name not in EXCLUDED_FILES:
                archive.write(path, f"{slug}/{path.name}")
        archive.writestr(f"{slug}/{CONFIG_FILENAME}", config)
    return buffer.getvalue()
