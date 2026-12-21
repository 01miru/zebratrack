from datetime import timedelta

import pytest
from django.utils import timezone

from apps.seo.models import SeoIssue
from apps.seo.rules import Finding
from apps.seo.services import IssueSyncResult, IssueSyncService

pytestmark = pytest.mark.django_db

NOINDEX = SeoIssue.Rule.NOINDEX
TITLE = SeoIssue.Rule.TITLE_TOO_LONG
META = SeoIssue.Rule.META_MISSING


def finding(rule, **details):
    return Finding(rule, "medium", details)


def test_creates_new_issues(make_page):
    page = make_page(1)
    result = IssueSyncService.call(page_ids=[page.pk], rules={NOINDEX, TITLE}, findings={page.pk: [finding(NOINDEX)]})
    assert result == IssueSyncResult(created=1, resolved=0)
    assert page.issues.get().rule == NOINDEX


def test_updates_details_and_keeps_ignored_flag(make_page):
    page = make_page(1)
    issue = SeoIssue.objects.create(page=page, rule=TITLE, severity="medium", details={"length": 70}, ignored=True)
    result = IssueSyncService.call(page_ids=[page.pk], rules={TITLE}, findings={page.pk: [finding(TITLE, length=65)]})
    issue.refresh_from_db()
    assert result == IssueSyncResult(created=0, resolved=0)
    assert (issue.details, issue.ignored, issue.resolved_at) == ({"length": 65}, True, None)


def test_resolves_only_issues_of_given_rules_and_pages(make_page):
    page, other = make_page(1), make_page(2)
    resolved = SeoIssue.objects.create(page=page, rule=TITLE, severity="medium")
    other_rule = SeoIssue.objects.create(page=page, rule=META, severity="high")
    other_page = SeoIssue.objects.create(page=other, rule=TITLE, severity="medium")
    result = IssueSyncService.call(page_ids=[page.pk], rules={TITLE}, findings={})
    assert result == IssueSyncResult(created=0, resolved=1)
    for issue in (resolved, other_rule, other_page):
        issue.refresh_from_db()
    assert resolved.resolved_at is not None
    assert other_rule.resolved_at is None
    assert other_page.resolved_at is None


def test_ignores_findings_of_other_rules(make_page):
    page = make_page(1)
    IssueSyncService.call(page_ids=[page.pk], rules={TITLE}, findings={page.pk: [finding(META)]})
    assert not SeoIssue.objects.exists()


def test_reappearing_problem_creates_new_issue(make_page):
    page = make_page(1)
    IssueSyncService.call(page_ids=[page.pk], rules={NOINDEX}, findings={page.pk: [finding(NOINDEX)]})
    IssueSyncService.call(page_ids=[page.pk], rules={NOINDEX}, findings={})
    IssueSyncService.call(page_ids=[page.pk], rules={NOINDEX}, findings={page.pk: [finding(NOINDEX)]})
    assert page.issues.count() == 2
    assert page.issues.filter(resolved_at__isnull=True).count() == 1


@pytest.mark.parametrize(("last_ignored", "expected"), [(True, True), (False, False)])
def test_reappearing_problem_keeps_latest_ignore_decision(make_page, last_ignored, expected):
    """Wraca decyzja z ostatnio rozwiązanego problemu tej strony i reguły."""
    page, other = make_page(1), make_page(2)
    now = timezone.now()
    SeoIssue.objects.create(
        page=page, rule=NOINDEX, severity="high", ignored=not last_ignored, resolved_at=now - timedelta(days=7)
    )
    SeoIssue.objects.create(page=page, rule=NOINDEX, severity="high", ignored=last_ignored, resolved_at=now)
    SeoIssue.objects.create(page=other, rule=NOINDEX, severity="high", ignored=True, resolved_at=now)
    SeoIssue.objects.create(page=page, rule=TITLE, severity="medium", ignored=True, resolved_at=now)
    IssueSyncService.call(
        page_ids=[page.pk, other.pk],
        rules={NOINDEX, TITLE, META},
        findings={page.pk: [finding(NOINDEX), finding(META)], other.pk: [finding(META)]},
    )
    reopened = page.issues.filter(resolved_at__isnull=True)
    assert reopened.get(rule=NOINDEX).ignored is expected
    assert reopened.get(rule=META).ignored is False
    assert other.issues.get(resolved_at__isnull=True).ignored is False
