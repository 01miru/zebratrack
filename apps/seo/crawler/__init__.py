"""Crawler audytu SEO: pobieranie adresów, mapy witryny i parsowanie HTML."""

from .fetcher import FetchResult, fetch, host_is_public
from .page_parser import PageData, parse_page, robots_noindex
from .sitemap import DEFAULT_SITEMAPS, MAX_SITEMAP_BYTES, SitemapError, parse_sitemap, robots_sitemaps, same_site_url

__all__ = [
    "DEFAULT_SITEMAPS",
    "MAX_SITEMAP_BYTES",
    "FetchResult",
    "PageData",
    "SitemapError",
    "fetch",
    "host_is_public",
    "parse_page",
    "parse_sitemap",
    "robots_noindex",
    "robots_sitemaps",
    "same_site_url",
]
