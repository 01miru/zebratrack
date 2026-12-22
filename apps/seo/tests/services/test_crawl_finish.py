import pytest

from apps.seo.models import SeoIssue, SeoPage
from apps.seo.services import FinishCrawlService

from ..conftest import OTHER_ORIGIN

pytestmark = pytest.mark.django_db


def open_rules(page):
    return set(page.issues.filter(resolved_at__isnull=True).values_list("rule", flat=True))


def test_marks_crawl_finished(crawl):
    result = FinishCrawlService.call(crawl)
    crawl.refresh_from_db()
    assert result == crawl
    assert crawl.status == "finished"
    assert crawl.finished_at is not None


def test_pages_missing_from_sitemap_are_removed_with_issues_resolved(crawl, make_page):
    kept = make_page(1, last_crawl=crawl)
    gone = make_page(2, noindex=True)
    issue = SeoIssue.objects.create(page=gone, rule=SeoIssue.Rule.NOINDEX, severity="high")
    other_site = make_page(3, origin=OTHER_ORIGIN, url=OTHER_ORIGIN + "/x")
    FinishCrawlService.call(crawl)
    for obj in (kept, gone, issue, other_site):
        obj.refresh_from_db()
    assert (kept.is_removed, gone.is_removed, other_site.is_removed) == (False, True, False)
    assert issue.resolved_at is not None


def test_detects_duplicates_within_language(crawl, make_page):
    title = "Buty do biegania - sklep z obuwiem sportowym"
    first = make_page(1, last_crawl=crawl, title=title)
    second = make_page(2, last_crawl=crawl, title=title.upper())
    english = make_page(3, last_crawl=crawl, title=title, lang="en")
    broken = make_page(4, last_crawl=crawl, title=title, status_code=404)
    FinishCrawlService.call(crawl)
    assert SeoIssue.Rule.TITLE_DUPLICATE in open_rules(first)
    assert SeoIssue.Rule.TITLE_DUPLICATE in open_rules(second)
    assert open_rules(english) == open_rules(broken) == set()
    assert first.issues.get(rule=SeoIssue.Rule.TITLE_DUPLICATE).details == {"count": 2}


def test_resolves_duplicates_that_disappeared(crawl, make_page):
    page = make_page(1, last_crawl=crawl)
    issue = SeoIssue.objects.create(page=page, rule=SeoIssue.Rule.META_DUPLICATE, severity="medium")
    page_rule = SeoIssue.objects.create(page=page, rule=SeoIssue.Rule.H1_MISSING, severity="medium")
    FinishCrawlService.call(crawl)
    issue.refresh_from_db()
    page_rule.refresh_from_db()
    assert issue.resolved_at is not None
    assert page_rule.resolved_at is None
    assert SeoPage.objects.get().is_removed is False


def test_incomplete_sitemap_does_not_remove_pages(crawl, make_page):
    crawl.sitemaps_incomplete = True
    crawl.save()
    page = make_page(1, noindex=True)
    issue = SeoIssue.objects.create(page=page, rule=SeoIssue.Rule.NOINDEX, severity="high")
    FinishCrawlService.call(crawl)
    page.refresh_from_db()
    issue.refresh_from_db()
    assert page.is_removed is False
    assert issue.resolved_at is None
