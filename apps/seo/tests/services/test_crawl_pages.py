import time

import pytest

from apps.seo.models import SeoCrawl, SeoIssue, SeoPage
from apps.seo.services import CrawlPagesService

from ..conftest import ORIGIN, WORDS, html, response

pytestmark = pytest.mark.django_db
LATER = float("inf")


@pytest.fixture
def pending(crawl, project):
    """Fabryka stron crawla `crawl` czekających na pobranie."""

    def make(path):
        return SeoPage.objects.create(project=project, origin=ORIGIN, url=ORIGIN + path, last_crawl=crawl)

    return make


def open_rules(page):
    return set(page.issues.filter(resolved_at__isnull=True).values_list("rule", flat=True))


def test_fetches_page_and_saves_html_data(site, crawl, pending):
    page = pending("/a")
    site.pages[page.url] = response(page.url, html())
    assert CrawlPagesService.call(crawl, deadline=LATER) is True
    page.refresh_from_db()
    assert (page.fetch_state, page.status_code, page.is_html, page.lang, page.h1_count) == ("done", 200, True, "pl", 1)
    assert page.title == "Poradnik - jak dobrać buty do biegania w terenie"
    assert page.fetched_at is not None
    assert open_rules(page) == set()
    crawl.refresh_from_db()
    assert crawl.pages_crawled == 1


def test_creates_issues_from_page_rules(site, crawl, pending):
    page = pending("/a")
    site.pages[page.url] = response(page.url, html(title="Krótki", description="", body="<p>mało</p>"))
    CrawlPagesService.call(crawl, deadline=LATER)
    assert open_rules(page) == {
        SeoIssue.Rule.TITLE_TOO_SHORT,
        SeoIssue.Rule.META_MISSING,
        SeoIssue.Rule.H1_MISSING,
        SeoIssue.Rule.THIN_CONTENT,
    }


def test_structured_data_is_saved_and_checked(site, crawl, pending):
    page = pending("/a")
    head = (
        '<script type="application/ld+json">{"@type": "Product", "name": "But"}</script>'
        '<script type="application/ld+json">{"@type": }</script>'
    )
    site.pages[page.url] = response(page.url, html(head=head))
    CrawlPagesService.call(crawl, deadline=LATER)
    page.refresh_from_db()
    assert (page.jsonld_types, page.jsonld_invalid) == (["Product"], 1)
    assert open_rules(page) == {SeoIssue.Rule.JSONLD_INVALID, SeoIssue.Rule.PRODUCT_INCOMPLETE}


def test_unreadable_microdata_does_not_discard_page(site, crawl, pending):
    page = pending("/a")
    body = f"<h1>Buty</h1><p>{WORDS}</p>" + '<div itemscope itemprop="a">' * 500
    site.pages[page.url] = response(page.url, html(head="", body=body))
    CrawlPagesService.call(crawl, deadline=LATER)
    page.refresh_from_db()
    assert (page.status_code, page.fetch_error, page.h1_count, page.structured_incomplete) == (200, "", 1, True)
    assert open_rules(page) == set()


def test_truncated_page_has_no_false_structured_data_issues(site, crawl, pending):
    page = pending("/a")
    body = html(head="").removesuffix("</body></html>") + '<script type="application/ld+json">{"@type": "Pro'
    site.pages[page.url] = response(page.url, body, truncated=True)
    CrawlPagesService.call(crawl, deadline=LATER)
    assert open_rules(page) == set()


def test_page_without_structured_data(site, crawl, pending):
    page = pending("/a")
    site.pages[page.url] = response(page.url, html(head=""))
    CrawlPagesService.call(crawl, deadline=LATER)
    assert open_rules(page) == {SeoIssue.Rule.STRUCTURED_DATA_MISSING}


@pytest.mark.parametrize(
    ("result", "rule"),
    [
        ({"status": 404}, SeoIssue.Rule.HTTP_ERROR),
        ({"status": 301, "location": "/b"}, SeoIssue.Rule.REDIRECT),
        ({"status": 0, "error": "Nieznany host."}, SeoIssue.Rule.FETCH_ERROR),
    ],
)
def test_non_content_responses_reset_content_fields(site, crawl, project, result, rule):
    page = SeoPage.objects.create(
        project=project,
        origin=ORIGIN,
        url=ORIGIN + "/a",
        last_crawl=crawl,
        title="Stary tytuł",
        h1_count=1,
        jsonld_types=["Product"],
    )
    site.pages[page.url] = response(page.url, "<title>Błąd</title>", **result)
    CrawlPagesService.call(crawl, deadline=LATER)
    page.refresh_from_db()
    assert open_rules(page) == {rule}
    assert (page.title, page.h1_count, page.jsonld_types) == ("", 0, [])


def test_saves_redirect_target_as_absolute_url(site, crawl, pending):
    page = pending("/a")
    site.pages[page.url] = response(page.url, status=301, location="/b")
    CrawlPagesService.call(crawl, deadline=LATER)
    page.refresh_from_db()
    assert page.redirect_to == ORIGIN + "/b"


def test_non_html_has_no_content_issues(site, crawl, pending):
    page = pending("/cennik.pdf")
    site.pages[page.url] = response(page.url, b"%PDF", content_type="application/pdf")
    CrawlPagesService.call(crawl, deadline=LATER)
    page.refresh_from_db()
    assert (page.is_html, open_rules(page)) == (False, set())


def test_x_robots_tag_header_sets_noindex(site, crawl, pending):
    page = pending("/a")
    site.pages[page.url] = response(page.url, html(), robots="noindex")
    CrawlPagesService.call(crawl, deadline=LATER)
    assert open_rules(page) == {SeoIssue.Rule.NOINDEX}


def test_refetch_resolves_fixed_issues(site, crawl, pending):
    page = pending("/a")
    site.pages[page.url] = response(page.url, html(description=""))
    CrawlPagesService.call(crawl, deadline=LATER)
    SeoPage.objects.filter(pk=page.pk).update(fetch_state=SeoPage.FetchState.PENDING)
    site.pages[page.url] = response(page.url, html())
    CrawlPagesService.call(crawl, deadline=LATER)
    issue = page.issues.get(rule=SeoIssue.Rule.META_MISSING)
    assert issue.resolved_at is not None


def test_stops_at_deadline_and_resumes(site, crawl, pending):
    first, second = pending("/a"), pending("/b")
    for page in (first, second):
        site.pages[page.url] = response(page.url, html())
    assert CrawlPagesService.call(crawl, deadline=time.monotonic()) is False
    assert site.requested == []
    assert CrawlPagesService.call(crawl, deadline=LATER) is True
    assert site.requested == [first.url, second.url]


def test_only_pages_of_this_crawl(site, crawl, project, make_page):
    other = SeoCrawl.objects.create(project=project, origin=ORIGIN)
    SeoPage.objects.create(project=project, origin=ORIGIN, url=ORIGIN + "/x", last_crawl=other)
    assert CrawlPagesService.call(crawl, deadline=LATER) is True
    assert site.requested == []


def test_failed_page_is_skipped_without_blocking_crawl(site, crawl, pending, monkeypatch):
    """Nieoczekiwany błąd przetwarzania jednej strony nie zatrzymuje crawla na tej stronie."""
    broken, ok = pending("/a"), pending("/b")
    issue = SeoIssue.objects.create(page=broken, rule=SeoIssue.Rule.H1_MISSING, severity="medium")
    site.pages[broken.url] = response(broken.url, html(title="Nowy tytuł strony, który się nie zapisze"))
    site.pages[ok.url] = response(ok.url, html())
    original_check = CrawlPagesService.check

    def check(self, page):
        if page.pk == broken.pk:
            raise ValueError("A string literal cannot contain NUL (0x00) characters.")
        return original_check(self, page)

    monkeypatch.setattr(CrawlPagesService, "check", check)
    assert CrawlPagesService.call(crawl, deadline=LATER) is True
    broken.refresh_from_db()
    ok.refresh_from_db()
    issue.refresh_from_db()
    assert (broken.fetch_state, broken.fetch_error, broken.title) == ("done", "Błąd przetwarzania strony.", "")
    assert issue.resolved_at is None
    assert (ok.fetch_state, ok.status_code) == ("done", 200)
    crawl.refresh_from_db()
    assert crawl.pages_crawled == 2


def test_strips_nul_characters_from_page_text(site, crawl, pending):
    page = pending("/a")
    site.pages[page.url] = response(page.url, html(title="Buty\x00 do biegania - poradnik dla każdego"))
    CrawlPagesService.call(crawl, deadline=LATER)
    page.refresh_from_db()
    assert page.title == "Buty do biegania - poradnik dla każdego"
