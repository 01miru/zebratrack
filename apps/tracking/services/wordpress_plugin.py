"""Serwis budujący archiwum ZIP wtyczki WordPress (boty AI) skonfigurowanej dla projektu."""

import io
import zipfile
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings

from ..models import Project
from .base import BaseService
from .exceptions import ProjectAccessError

PLUGIN_SLUG = "zebratrack-ai-bots"
PLUGIN_DIR = Path(settings.BASE_DIR) / "integrations" / "wordpress" / PLUGIN_SLUG
# Plik z konfiguracją projektu, który wtyczka czyta, gdy nie ma ustawień w wp-config.php ani w panelu.
CONFIG_FILENAME = "config.php"
# Pliki z katalogu wtyczki, których nie dołączamy do ZIP-a (dokumentacja dla deweloperów, lokalny config).
EXCLUDED_FILES = frozenset({CONFIG_FILENAME, "README.md"})


@dataclass(frozen=True)
class PluginArchive:
    """Gotowe archiwum wtyczki do pobrania."""

    filename: str
    content: bytes


def php_string(value: str) -> str:
    """Zwraca wartość jako literał PHP w apostrofach."""
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def config_php(endpoint: str, project_id: int, ingest_key: str) -> str:
    """Zwraca treść config.php z ustawieniami projektu."""
    return (
        "<?php\n"
        "// Wygenerowane przez panel ZebraTrack. Zawiera klucz serwerowy: nie publikuj tego pliku.\n"
        "if (!defined('ABSPATH')) {\n    exit;\n}\n\n"
        "return [\n"
        f"    'endpoint' => {php_string(endpoint)},\n"
        f"    'project_id' => {php_string(str(project_id))},\n"
        f"    'ingest_key' => {php_string(ingest_key)},\n"
        "];\n"
    )


class WordPressPluginService(BaseService[PluginArchive]):
    """Pakuje wtyczkę WordPress z dołączonym config.php projektu (endpoint, ID, klucz serwerowy)."""

    def __init__(self, project_id: int, bot_endpoint: str) -> None:
        self.project_id = project_id
        self.bot_endpoint = bot_endpoint

    def execute(self) -> PluginArchive:
        """Zwraca archiwum ZIP; zgłasza ProjectAccessError, gdy projekt nie istnieje."""
        ingest_key = Project.objects.filter(pk=self.project_id).values_list("ingest_key", flat=True).first()
        if ingest_key is None:
            raise ProjectAccessError("Projekt nie istnieje.")

        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(PLUGIN_DIR.iterdir()):
                if path.is_file() and path.name not in EXCLUDED_FILES:
                    archive.write(path, f"{PLUGIN_SLUG}/{path.name}")
            archive.writestr(
                f"{PLUGIN_SLUG}/{CONFIG_FILENAME}", config_php(self.bot_endpoint, self.project_id, ingest_key)
            )
        return PluginArchive(filename=f"{PLUGIN_SLUG}-projekt-{self.project_id}.zip", content=buffer.getvalue())
