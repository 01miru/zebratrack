"""Modele aplikacji seo: jeden model na plik."""

from .seo_crawl import SeoCrawl, SeoCrawlQuerySet
from .seo_issue import SeoIssue
from .seo_page import SeoPage, SeoPageQuerySet

__all__ = ["SeoCrawl", "SeoCrawlQuerySet", "SeoIssue", "SeoPage", "SeoPageQuerySet"]
