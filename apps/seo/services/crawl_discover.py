"""Serwis odczytu mapy witryny na początku crawla."""

from collections import deque
from urllib.parse import urljoin

from django.db import transaction

from apps.tracking.services import BaseService

from .. import crawler
from ..models import SeoCrawl, SeoPage
from .exceptions import CrawlError

# Limity jednego crawla: liczba stron i liczba odczytanych map (indeksy map bywają zagnieżdżone).
MAX_PAGES = 5000
MAX_SITEMAPS = 100
CHUNK = 500
# Kody oznaczające, że mapy nie ma (a nie chwilowy błąd serwera).
GONE_STATUSES = frozenset({404, 410})


class DiscoverPagesService(BaseService[int]):
    """Odczytuje mapy witryny i zapisuje jej adresy jako strony do pobrania w tym crawlu.

    Mapy szuka w wierszach `Sitemap:` robots.txt, a gdy ich nie ma, pod typowymi adresami (`/sitemap.xml`,
    `/sitemap_index.xml`, `/wp-sitemap.xml`). Indeksy map są rozwijane, przekierowania w obrębie witryny
    są śledzone, a adresy spoza witryny pomijane. Zwraca liczbę znalezionych stron.

    Gdy mapy wskazanej w robots.txt, indeksie map albo przekierowaniu nie udało się odczytać (błąd połączenia,
    błąd serwera, niepoprawny XML) albo nie odczytano wszystkich map, crawl dostaje `sitemaps_incomplete`:
    chwilowa awaria mapy nie może oznaczyć jej stron jako usuniętych.

    Attributes:
        crawl: Trwający crawl.
    """

    def __init__(self, crawl: SeoCrawl) -> None:
        self.crawl = crawl
        self.origin = crawl.origin
        self.guessed: set[str] = set()
        self.incomplete = False

    def execute(self) -> int:
        """Zapisuje strony z map witryny; zgłasza CrawlError, gdy nie znaleziono żadnej."""
        urls = self.collect(self.start_sitemaps())
        if not urls:
            raise CrawlError("Nie znaleziono adresów w mapie witryny (robots.txt, /sitemap.xml).")
        with transaction.atomic():
            self.save(urls)
            self.crawl.discovered = True
            self.crawl.pages_found = len(urls)
            self.crawl.sitemaps_incomplete = self.incomplete
            self.crawl.save(update_fields=["discovered", "pages_found", "sitemaps_incomplete"])
        return len(urls)

    def start_sitemaps(self) -> list[str]:
        """Mapy z robots.txt albo typowe adresy map."""
        robots = crawler.fetch(self.origin + "/robots.txt")
        listed = crawler.robots_sitemaps(robots.text) if robots.status == 200 else []
        own = [url for raw in listed if (url := crawler.same_site_url(raw, self.origin))]
        if own:
            return own
        # Typowe adresy to tylko próby: ich brak albo błąd nie świadczy o niepełnej mapie.
        self.guessed = {self.origin + path for path in crawler.DEFAULT_SITEMAPS}
        return list(self.guessed)

    def collect(self, sitemaps: list[str]) -> list[str]:
        """Zwraca adresy stron z map (bez duplikatów, najwyżej MAX_PAGES)."""
        queue, seen = deque(sitemaps), set(sitemaps)
        pages: dict[str, None] = {}  # słownik zachowuje kolejność adresów z map
        fetched = 0
        while queue and fetched < MAX_SITEMAPS and len(pages) < MAX_PAGES:
            fetched += 1
            for url in self.read(queue.popleft(), pages):
                if url not in seen:
                    seen.add(url)
                    queue.append(url)
        if queue and len(pages) < MAX_PAGES:
            self.incomplete = True  # zabrakło limitu map, a nie stron
        return list(pages)[:MAX_PAGES]

    def read(self, sitemap: str, pages: dict[str, None]) -> list[str]:
        """Dopisuje do `pages` adresy z mapy i zwraca mapy do odczytania (podrzędne albo cel przekierowania)."""
        result = crawler.fetch(sitemap, max_bytes=crawler.MAX_SITEMAP_BYTES)
        if 300 <= result.status < 400:
            target = crawler.same_site_url(urljoin(sitemap, result.location), self.origin)
            return [target] if target else []
        if result.status != 200:
            if result.status not in GONE_STATUSES:
                self.mark_unread(sitemap)
            return []
        try:
            found, children = crawler.parse_sitemap(result.body)
        except crawler.SitemapError:
            self.mark_unread(sitemap)
            return []
        pages.update(dict.fromkeys(url for raw in found if (url := crawler.same_site_url(raw, self.origin))))
        return [url for raw in children if (url := crawler.same_site_url(raw, self.origin))]

    def mark_unread(self, sitemap: str) -> None:
        """Zapamiętuje, że nie udało się odczytać mapy (próby typowych adresów się nie liczą)."""
        if sitemap not in self.guessed:
            self.incomplete = True

    def save(self, urls: list[str]) -> None:
        """Oznacza znane strony jako do pobrania w tym crawlu, a nowe tworzy."""
        site = SeoPage.objects.filter(project=self.crawl.project, origin=self.origin)
        for start in range(0, len(urls), CHUNK):
            chunk = urls[start : start + CHUNK]
            site.filter(url__in=chunk).update(
                last_crawl=self.crawl, fetch_state=SeoPage.FetchState.PENDING, is_removed=False
            )
            known = set(site.filter(url__in=chunk).values_list("url", flat=True))
            SeoPage.objects.bulk_create(
                SeoPage(project=self.crawl.project, origin=self.origin, url=url, last_crawl=self.crawl)
                for url in chunk
                if url not in known
            )
