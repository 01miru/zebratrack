"""Przestarzały widok skryptu zebratrack.js wskazywanego po ID projektu."""

from .script import TrackerScriptView


class LegacyTrackerScriptView(TrackerScriptView):
    """Serwuje skrypt pod starym adresem `/zebratrack/<ID>.js` (tagi i wtyczki sprzed klucza publicznego)."""

    url_kwarg = "project_id"
    lookup_field = "pk"
