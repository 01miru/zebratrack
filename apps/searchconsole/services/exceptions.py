"""Wyjątki warstwy serwisów aplikacji searchconsole."""


class SearchConsoleServiceError(Exception):
    """Bazowy błąd serwisów Search Console."""


class PropertyLinkError(SearchConsoleServiceError):
    """Usługi nie da się podpiąć do projektu; komunikat trafia do panelu."""


class LinkImportError(SearchConsoleServiceError):
    """Pliku z linkami nie da się zaimportować; komunikat trafia do panelu."""


class PropertyRemovedError(SearchConsoleServiceError):
    """Usługę odpięto w trakcie synchronizacji."""
