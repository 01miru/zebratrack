"""Crawler audytu SEO: pobieranie adresów, mapy witryny, parsowanie HTML i dane strukturalne."""

from .fetcher import FetchResult, fetch, host_is_public
from .page_parser import PageData, parse_page, robots_noindex
from .sitemap import DEFAULT_SITEMAPS, MAX_SITEMAP_BYTES, SitemapError, parse_sitemap, robots_sitemaps, same_site_url
from .structured_data import StructuredData, load_parsers, parse_structured_data

__all__ = [
    "DEFAULT_SITEMAPS",
    "MAX_SITEMAP_BYTES",
    "FetchResult",
    "PageData",
    "SitemapError",
    "StructuredData",
    "fetch",
    "host_is_public",
    "load_parsers",
    "parse_page",
    "parse_sitemap",
    "parse_structured_data",
    "robots_noindex",
    "robots_sitemaps",
    "same_site_url",
]
