import pytest

from apps.seo.models import SeoIssue
from apps.seo.services import IgnoreIssuesService

pytestmark = pytest.mark.django_db


@pytest.fixture
def issues(make_page):
    page = make_page(1)
    SeoIssue.objects.create(page=page, rule=SeoIssue.Rule.NOINDEX, severity="medium")
    SeoIssue.objects.create(page=page, rule=SeoIssue.Rule.META_MISSING, severity="high", ignored=True)
    return SeoIssue.objects.all()


def test_ignores_issues_and_counts_changed(issues):
    assert IgnoreIssuesService.call(issues) == 1
    assert all(issue.ignored for issue in issues)


def test_restores_issues(issues):
    assert IgnoreIssuesService.call(issues, ignored=False) == 1
    assert not any(issue.ignored for issue in issues)
