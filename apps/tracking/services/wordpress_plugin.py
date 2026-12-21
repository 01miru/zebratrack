"""Serwis budujący archiwum ZIP wtyczki WordPress (boty AI) skonfigurowanej dla projektu."""

from pathlib import Path

from django.conf import settings

from .plugin_archive import PluginArchiveService

PLUGIN_SLUG = "zebratrack-ai-bots"
PLUGIN_DIR = Path(settings.BASE_DIR) / "integrations" / "wordpress" / PLUGIN_SLUG


class WordPressPluginService(PluginArchiveService):
    """Pakuje wtyczkę WordPress z dołączonym config.php projektu (endpoint, ID, klucz serwerowy, adres skryptu JS)."""

    slug = PLUGIN_SLUG
    source_dir = PLUGIN_DIR
    guard = "ABSPATH"
