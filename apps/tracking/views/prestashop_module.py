"""Widok panelu zwracający ZIP modułu PrestaShop skonfigurowanego dla projektu."""

from ..services import PrestaShopModuleService
from .plugin_download import PluginDownloadView


class PrestaShopModuleView(PluginDownloadView):
    """Zwraca moduł do instalacji w PrestaShop (Moduły → Module Manager → Wgraj moduł)."""

    service_class = PrestaShopModuleService
