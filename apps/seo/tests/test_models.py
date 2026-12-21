import pytest
from django.db import IntegrityError
from django.utils import timezone

from apps.seo.models import SeoCrawl, SeoIssue, SeoPage

from .conftest import ORIGIN

pytestmark = pytest.mark.django_db


def test_active_excludes_removed_pages(make_page):
    kept = make_page(1)
    make_page(2, is_removed=True)
    assert list(SeoPage.objects.active()) == [kept]


def test_with_content_requires_html_with_status_200(make_page):
    ok = make_page(1)
    make_page(2, status_code=404)
    make_page(3, is_html=False)
    assert list(SeoPage.objects.active().with_content()) == [ok]
    assert ok.has_content is True


def test_page_unique_per_site_and_url(make_page):
    make_page(1)
    with pytest.raises(IntegrityError):
        make_page(1)


def test_only_one_open_issue_per_rule(make_page):
    page = make_page(1)
    SeoIssue.objects.create(page=page, rule=SeoIssue.Rule.NOINDEX, severity="high", resolved_at=timezone.now())
    SeoIssue.objects.create(page=page, rule=SeoIssue.Rule.NOINDEX, severity="high")
    with pytest.raises(IntegrityError):
        SeoIssue.objects.create(page=page, rule=SeoIssue.Rule.NOINDEX, severity="high")


def test_pending_crawls(project):
    statuses = [SeoCrawl.Status.QUEUED, SeoCrawl.Status.RUNNING, SeoCrawl.Status.FINISHED, SeoCrawl.Status.FAILED]
    crawls = [SeoCrawl.objects.create(project=project, origin=ORIGIN, status=status) for status in statuses]
    assert set(SeoCrawl.objects.pending()) == set(crawls[:2])


def test_str(make_page):
    page = make_page(1)
    issue = SeoIssue.objects.create(page=page, rule=SeoIssue.Rule.NOINDEX, severity="high")
    assert str(page) == page.url
    assert str(issue) == f"Strona z noindex w sitemapie: {page.url}"
