"""Serwis budujący archiwum ZIP modułu PrestaShop (boty AI) skonfigurowanego dla projektu."""

from pathlib import Path

from django.conf import settings

from .plugin_archive import PluginArchiveService

MODULE_SLUG = "zebratrackaibots"
MODULE_DIR = Path(settings.BASE_DIR) / "integrations" / "prestashop" / MODULE_SLUG


class PrestaShopModuleService(PluginArchiveService):
    """Pakuje moduł PrestaShop z dołączonym config.php projektu (endpoint, ID, klucz serwerowy, adres skryptu JS)."""

    slug = MODULE_SLUG
    source_dir = MODULE_DIR
    guard = "_PS_VERSION_"
