from datetime import timedelta

import pytest
from django.utils import timezone

from apps.seo.models import SeoCrawl, SeoIssue
from apps.seo.services import SeoAuditReportService

from ..conftest import ORIGIN, OTHER_ORIGIN

pytestmark = pytest.mark.django_db


def issue(page, rule, severity, **fields):
    return SeoIssue.objects.create(page=page, rule=rule, severity=severity, **fields)


def test_counts_open_unignored_issues_of_active_pages(project, make_page):
    first, second = make_page(1), make_page(2)
    removed = make_page(3, is_removed=True)
    issue(first, SeoIssue.Rule.META_MISSING, "high")
    issue(second, SeoIssue.Rule.META_MISSING, "high")
    issue(first, SeoIssue.Rule.URL_TOO_LONG, "low")
    issue(first, SeoIssue.Rule.NOINDEX, "medium", ignored=True)
    issue(second, SeoIssue.Rule.NOINDEX, "medium", resolved_at=timezone.now())
    issue(removed, SeoIssue.Rule.TITLE_MISSING, "high")

    report = SeoAuditReportService.call(project)
    assert [(rule.rule, rule.pages) for rule in report.rules] == [("meta_missing", 2), ("url_too_long", 1)]
    assert report.rules[0].label == "Brak meta description"
    assert report.by_severity == {"high": 2, "medium": 0, "low": 1}
    assert report.issues == 3
    assert report.severities == [("Wysoki", 2), ("Średni", 0), ("Niski", 1)]


def test_ignores_other_projects(project, other_project, make_page):
    page = make_page(1, project=other_project)
    issue(page, SeoIssue.Rule.META_MISSING, "high")
    report = SeoAuditReportService.call(project)
    assert (report.rules, report.pages) == ([], 0)


def test_lists_project_sites_with_crawl_state(project, make_page):
    make_page(1)
    make_page(2)
    make_page(3, is_removed=True)
    now = timezone.now()
    SeoCrawl.objects.create(project=project, origin=ORIGIN, status="finished", finished_at=now - timedelta(days=3))
    last = SeoCrawl.objects.create(project=project, origin=ORIGIN, status="finished", finished_at=now)
    queued = SeoCrawl.objects.create(project=project, origin=ORIGIN)

    sites = SeoAuditReportService.call(project).sites
    assert [(site.origin, site.pages) for site in sites] == [(OTHER_ORIGIN, 0), (ORIGIN, 2)]
    assert (sites[1].last_finished, sites[1].latest, sites[1].pending) == (last, queued, True)
    assert (sites[0].last_finished, sites[0].latest, sites[0].pending) == (None, None, False)
