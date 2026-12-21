"""Wspólna baza serwisów pakujących wtyczki/moduły (WordPress, PrestaShop) do ZIP-a skonfigurowanego dla projektu."""

from dataclasses import dataclass
from pathlib import Path

from ..helpers import config_php, zip_plugin
from ..models import Project
from .base import BaseService
from .exceptions import ProjectAccessError


@dataclass(frozen=True)
class PluginArchive:
    """Gotowe archiwum wtyczki do pobrania."""

    filename: str
    content: bytes


class PluginArchiveService(BaseService[PluginArchive]):
    """Pakuje katalog wtyczki z dołączonym config.php projektu; podklasy ustawiają `slug`, `source_dir` i `guard`."""

    slug: str
    source_dir: Path
    guard: str  # stała platformy chroniąca config.php (ABSPATH, _PS_VERSION_)

    def __init__(self, project_id: int, bot_endpoint: str, script_url: str) -> None:
        self.project_id = project_id
        self.bot_endpoint = bot_endpoint
        self.script_url = script_url

    def execute(self) -> PluginArchive:
        """Zwraca archiwum ZIP; zgłasza ProjectAccessError, gdy projekt nie istnieje."""
        ingest_key = self._ingest_key()
        config = config_php(self.guard, self.bot_endpoint, self.project_id, ingest_key, self.script_url)
        content = zip_plugin(self.source_dir, self.slug, config)
        return PluginArchive(filename=f"{self.slug}-projekt-{self.project_id}.zip", content=content)

    def _ingest_key(self) -> str:
        ingest_key = Project.objects.filter(pk=self.project_id).values_list("ingest_key", flat=True).first()
        if ingest_key is None:
            raise ProjectAccessError("Projekt nie istnieje.")
        return ingest_key
