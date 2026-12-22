import pytest
from django.contrib import admin
from django.urls import reverse
from django.utils import timezone

from apps.seo.admin import SeoIssueAdmin
from apps.seo.models import SeoIssue

pytestmark = pytest.mark.django_db
ISSUES = reverse("admin:seo_seoissue_changelist")


@pytest.fixture
def issues(make_page):
    """Otwarty, rozwiązany i otwarty problem usuniętej strony."""
    page, removed = make_page(1), make_page(2, is_removed=True)
    return {
        "open": SeoIssue.objects.create(page=page, rule=SeoIssue.Rule.NOINDEX, severity="medium"),
        "resolved": SeoIssue.objects.create(
            page=page, rule=SeoIssue.Rule.META_MISSING, severity="high", resolved_at=timezone.now()
        ),
        "removed": SeoIssue.objects.create(page=removed, rule=SeoIssue.Rule.NOINDEX, severity="medium"),
    }


def listed(response):
    return set(response.context["cl"].result_list)


@pytest.mark.parametrize(
    ("status", "expected"),
    [(None, {"open"}), ("open", {"open"}), ("resolved", {"resolved"}), ("all", {"open", "resolved", "removed"})],
)
def test_status_filter(admin_client, issues, status, expected):
    response = admin_client.get(ISSUES, {"status": status} if status else {})
    assert response.status_code == 200
    assert listed(response) == {issues[name] for name in expected}


def test_ignore_and_restore_actions(admin_client, issues):
    issue = issues["open"]
    admin_client.post(ISSUES, {"action": "ignore", "_selected_action": [issue.pk]})
    issue.refresh_from_db()
    assert issue.ignored is True
    admin_client.post(ISSUES, {"action": "restore", "_selected_action": [issue.pk]})
    issue.refresh_from_db()
    assert issue.ignored is False


@pytest.mark.parametrize(("ignored", "text"), [(True, "Tak"), (False, "–")])
def test_ignored_column_text(ignored, text):
    column = SeoIssueAdmin(SeoIssue, admin.site).ignored_text
    assert column(SeoIssue(ignored=ignored)) == text


def test_issues_cannot_be_added(admin_client):
    assert admin_client.get(reverse("admin:seo_seoissue_add")).status_code == 403


@pytest.mark.parametrize("model", ["seopage", "seocrawl"])
def test_read_only_changelists(admin_client, issues, model):
    assert admin_client.get(reverse(f"admin:seo_{model}_changelist")).status_code == 200
    assert admin_client.get(reverse(f"admin:seo_{model}_add")).status_code == 403


def test_page_list_shows_open_issue_count(admin_client, issues):
    response = admin_client.get(reverse("admin:seo_seopage_changelist"))
    counts = {page.url.rsplit("-", 1)[1]: page.open_issue_count for page in response.context["cl"].result_list}
    assert counts == {"1": 1, "2": 1}


def test_page_list_shows_structured_data_types(admin_client, make_page):
    make_page(1, jsonld_types=["Product", "Offer"], microdata_types=["Product", "BreadcrumbList"])
    response = admin_client.get(reverse("admin:seo_seopage_changelist"))
    assert "Product, Offer, BreadcrumbList" in response.content.decode()
