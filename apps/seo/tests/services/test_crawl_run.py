import time

import pytest

from apps.seo.models import SeoCrawl, SeoPage
from apps.seo.services import FinishCrawlService, RunCrawlService

from ..conftest import ORIGIN, html, response

pytestmark = pytest.mark.django_db
NS = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
LATER = float("inf")


@pytest.fixture
def sitemap(site):
    """Witryna z mapą dwóch poprawnych stron."""
    urls = [ORIGIN + "/a", ORIGIN + "/b"]
    body = f"<urlset {NS}>" + "".join(f"<url><loc>{url}</loc></url>" for url in urls) + "</urlset>"
    site.pages[ORIGIN + "/sitemap.xml"] = response(ORIGIN + "/sitemap.xml", body, content_type="application/xml")
    for url in urls:
        site.pages[url] = response(url, html(title=f"Strona {url} - poradnik dla biegaczy"))
    return site


def test_runs_whole_crawl(sitemap, crawl):
    result = RunCrawlService.call(crawl, deadline=LATER)
    assert (result.status, result.pages_found) == (SeoCrawl.Status.FINISHED, 2)
    crawl.refresh_from_db()
    assert crawl.pages_crawled == 2
    assert SeoPage.objects.filter(fetch_state="done").count() == 2


def test_resumes_interrupted_crawl(sitemap, crawl):
    assert RunCrawlService.call(crawl, deadline=time.monotonic()).status == SeoCrawl.Status.RUNNING
    crawl.refresh_from_db()
    assert crawl.discovered is True
    requested = len(sitemap.requested)
    assert RunCrawlService.call(crawl, deadline=LATER).status == SeoCrawl.Status.FINISHED
    assert ORIGIN + "/sitemap.xml" not in sitemap.requested[requested:]


def test_missing_sitemap_fails_crawl(site, crawl):
    result = RunCrawlService.call(crawl, deadline=LATER)
    crawl.refresh_from_db()
    assert result.status == crawl.status == SeoCrawl.Status.FAILED
    assert "Nie znaleziono adresów" in crawl.error
    assert crawl.finished_at is not None


def test_unexpected_error_fails_crawl_instead_of_blocking_queue(sitemap, crawl, monkeypatch):
    def broken(self):
        raise RuntimeError("awaria")

    monkeypatch.setattr(FinishCrawlService, "execute", broken)
    result = RunCrawlService.call(crawl, deadline=LATER)
    crawl.refresh_from_db()
    assert result.status == crawl.status == SeoCrawl.Status.FAILED
    assert crawl.error == "Nieoczekiwany błąd crawla (RuntimeError)."
    assert crawl.finished_at is not None
