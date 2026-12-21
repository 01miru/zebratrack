"""Widok panelu zwracający ZIP wtyczki WordPress skonfigurowanej dla projektu."""

from ..services import WordPressPluginService
from .plugin_download import PluginDownloadView


class WordPressPluginView(PluginDownloadView):
    """Zwraca wtyczkę do instalacji w WordPressie (Wtyczki → Dodaj nową → Wyślij wtyczkę na serwer)."""

    service_class = WordPressPluginService
