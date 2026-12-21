"""Wyjątki warstwy serwisów aplikacji seo."""


class SeoServiceError(Exception):
    """Bazowy błąd serwisów audytu SEO."""


class CrawlOriginError(SeoServiceError):
    """Witryna nie należy do projektu (albo projekt jest nieaktywny)."""


class CrawlError(SeoServiceError):
    """Crawla nie da się przeprowadzić (np. brak mapy witryny); komunikat trafia do panelu."""
