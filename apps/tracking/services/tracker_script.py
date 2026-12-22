"""Serwis budujący skrypt zebratrack.js skonfigurowany dla projektu."""

import hashlib
import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import rjsmin

from ..models import Project
from ..validation import AI_BOT_PATTERN
from .base import BaseService
from .exceptions import ProjectAccessError

SCRIPT_PATH = Path(__file__).resolve().parent.parent / "assets" / "zebratrack.js"

# Znaczniki w CONFIG szablonu (razem z apostrofami literału JS).
API_BASE_URL_MARKER = "'__ZT_API_BASE_URL__'"
PROJECT_ID_MARKER = "'__ZT_PROJECT_ID__'"
PRIVACY_MODE_MARKER = "'__ZT_PRIVACY_MODE__'"
# Wzorzec User-Agentów botów AI: stały dla wersji kodu, więc wstawiany już w szablonie bazowym.
BOT_PATTERN_MARKER = "'__ZT_BOT_PATTERN__'"
MARKERS = (API_BASE_URL_MARKER, PROJECT_ID_MARKER, PRIVACY_MODE_MARKER, BOT_PATTERN_MARKER)


@dataclass(frozen=True)
class BaseScript:
    """Zminifikowany szablon skryptu z wersją wyliczoną z treści źródła."""

    content: str
    version: str


@dataclass(frozen=True)
class TrackerScript:
    """Skrypt gotowy do wysłania przeglądarce."""

    content: str
    version: str
    etag: str


@cache
def load_base_script() -> BaseScript:
    """Wczytuje i minifikuje szablon skryptu (raz na proces).

    Returns:
        Zminifikowany szablon z wstawionym wzorcem botów AI oraz wersję: pierwsze 12 znaków sha256
        źródła i wzorca (zmiana listy botów też zmienia wersję i ETag).

    Raises:
        RuntimeError: Gdy w szablonie brakuje znacznika konfiguracji.
    """
    source = SCRIPT_PATH.read_text(encoding="utf-8")
    minified = str(rjsmin.jsmin(source))
    missing = [marker for marker in MARKERS if minified.count(marker) != 1]
    if missing:
        raise RuntimeError(f"Szablon {SCRIPT_PATH.name} nie zawiera znaczników: {', '.join(missing)}.")
    version = hashlib.sha256(f"{source}\n{AI_BOT_PATTERN}".encode()).hexdigest()[:12]
    return BaseScript(content=minified.replace(BOT_PATTERN_MARKER, js_literal(AI_BOT_PATTERN)), version=version)


def js_literal(value: str | int) -> str:
    """Zwraca wartość jako literał JS bezpieczny także wewnątrz tagu <script>."""
    return json.dumps(value).replace("</", "<\\/")


class TrackerScriptService(BaseService[TrackerScript]):
    """Buduje zminifikowany skrypt z adresem API i konfiguracją aktywnego projektu."""

    def __init__(self, lookup: dict[str, str | int], api_base_url: str) -> None:
        """Przyjmuje kryterium wyboru projektu, np. ``{"public_key": ...}`` albo ``{"pk": ...}``."""
        self.lookup = lookup
        self.api_base_url = api_base_url

    def execute(self) -> TrackerScript:
        """Zwraca skrypt projektu; zgłasza ProjectAccessError dla nieaktywnego lub brakującego projektu."""
        row = Project.objects.filter(**self.lookup, is_active=True).values_list("pk", "privacy_mode").first()
        if row is None:
            raise ProjectAccessError("Projekt nie istnieje lub jest nieaktywny.")
        project_id, privacy_mode = row

        base = load_base_script()
        content = (
            base.content.replace(API_BASE_URL_MARKER, js_literal(self.api_base_url))
            .replace(PROJECT_ID_MARKER, js_literal(project_id))
            .replace(PRIVACY_MODE_MARKER, js_literal(privacy_mode))
        )
        fingerprint = "|".join((base.version, self.api_base_url, str(project_id), privacy_mode))
        return TrackerScript(
            content=f"/*! ZebraTrack {base.version} */\n{content}",
            version=base.version,
            etag=hashlib.sha256(fingerprint.encode()).hexdigest()[:16],
        )
