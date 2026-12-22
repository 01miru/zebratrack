import pytest

from apps.seo.models import SeoPage
from apps.seo.services import CrawlError, DiscoverPagesService
from apps.seo.services import crawl_discover

from ..conftest import ORIGIN, response

pytestmark = pytest.mark.django_db
NS = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'


def urlset(*paths):
    return f"<urlset {NS}>" + "".join(f"<url><loc>{ORIGIN}{path}</loc></url>" for path in paths) + "</urlset>"


def index(*urls):
    return f"<sitemapindex {NS}>" + "".join(f"<sitemap><loc>{url}</loc></sitemap>" for url in urls) + "</sitemapindex>"


def add(site, url, body="", **kwargs):
    site.pages[url] = response(url, body, content_type="application/xml", **kwargs)


def test_reads_sitemaps_listed_in_robots(site, crawl):
    add(site, ORIGIN + "/robots.txt", f"Sitemap: {ORIGIN}/index.xml\nSitemap: https://obcy.test/s.xml")
    add(site, ORIGIN + "/index.xml", index(ORIGIN + "/posts.xml", ORIGIN + "/pages.xml", "https://obcy.test/x.xml"))
    add(site, ORIGIN + "/posts.xml", urlset("/a", "/b"))
    add(site, ORIGIN + "/pages.xml", urlset("/b", "/c") + "")
    assert DiscoverPagesService.call(crawl) == 3
    assert set(SeoPage.objects.values_list("url", flat=True)) == {ORIGIN + "/a", ORIGIN + "/b", ORIGIN + "/c"}
    assert "https://obcy.test/s.xml" not in site.requested
    crawl.refresh_from_db()
    assert (crawl.discovered, crawl.pages_found) == (True, 3)


def test_falls_back_to_default_sitemaps_and_follows_redirects(site, crawl):
    add(site, ORIGIN + "/sitemap.xml", status=301, location="/sitemap_index.xml")
    add(site, ORIGIN + "/sitemap_index.xml", urlset("/a"))
    assert DiscoverPagesService.call(crawl) == 1


def test_skips_other_sites_and_invalid_sitemaps(site, crawl):
    add(site, ORIGIN + "/sitemap.xml", urlset("/a").replace(f"{ORIGIN}/a", "https://obcy.test/a"))
    add(site, ORIGIN + "/wp-sitemap.xml", "<html>nie mapa</html>")
    with pytest.raises(CrawlError):
        DiscoverPagesService.call(crawl)


def test_marks_known_pages_pending_and_restores_removed(site, crawl, make_page):
    known = make_page(1, url=ORIGIN + "/a", is_removed=True, last_crawl=None)
    add(site, ORIGIN + "/sitemap.xml", urlset("/a", "/b"))
    DiscoverPagesService.call(crawl)
    known.refresh_from_db()
    assert (known.last_crawl, known.fetch_state, known.is_removed) == (crawl, "pending", False)
    assert known.title  # dane z poprzedniego crawla zostają do czasu pobrania
    assert SeoPage.objects.get(url=ORIGIN + "/b").last_crawl == crawl


def test_limits_number_of_pages(site, crawl, monkeypatch):
    monkeypatch.setattr(crawl_discover, "MAX_PAGES", 2)
    add(site, ORIGIN + "/sitemap.xml", urlset("/a", "/b", "/c"))
    assert DiscoverPagesService.call(crawl) == 2


@pytest.mark.parametrize(
    ("child", "incomplete"),
    [
        ({"status": 0, "error": "Przekroczony czas odpowiedzi."}, True),
        ({"status": 503}, True),
        ({"body": "<urlset><url><loc>uci"}, True),
        ({"status": 404}, False),
        ({"body": urlset("/b")}, False),
    ],
)
def test_marks_sitemaps_incomplete_when_listed_sitemap_cannot_be_read(site, crawl, child, incomplete):
    add(site, ORIGIN + "/robots.txt", f"Sitemap: {ORIGIN}/index.xml")
    add(site, ORIGIN + "/index.xml", index(ORIGIN + "/pages.xml", ORIGIN + "/products.xml"))
    add(site, ORIGIN + "/pages.xml", urlset("/a"))
    add(site, ORIGIN + "/products.xml", **child)
    DiscoverPagesService.call(crawl)
    crawl.refresh_from_db()
    assert crawl.sitemaps_incomplete is incomplete


def test_failed_default_sitemap_guesses_do_not_mark_incomplete(site, crawl):
    add(site, ORIGIN + "/sitemap.xml", urlset("/a"))
    add(site, ORIGIN + "/sitemap_index.xml", status=500)
    add(site, ORIGIN + "/wp-sitemap.xml", "<html>strona błędu</html>")
    DiscoverPagesService.call(crawl)
    crawl.refresh_from_db()
    assert crawl.sitemaps_incomplete is False


def test_sitemap_limit_marks_incomplete(site, crawl, monkeypatch):
    monkeypatch.setattr(crawl_discover, "MAX_SITEMAPS", 2)
    add(site, ORIGIN + "/robots.txt", f"Sitemap: {ORIGIN}/index.xml")
    add(site, ORIGIN + "/index.xml", index(*(f"{ORIGIN}/s{n}.xml" for n in range(3))))
    for n in range(3):
        add(site, f"{ORIGIN}/s{n}.xml", urlset(f"/p{n}"))
    DiscoverPagesService.call(crawl)
    crawl.refresh_from_db()
    assert crawl.sitemaps_incomplete is True
