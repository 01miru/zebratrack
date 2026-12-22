import pytest
from django.urls import reverse

from apps.seo.helpers import (
    CRAWL_STYLES,
    SEVERITY_STYLES,
    describe_details,
    file_lock,
    issues_url,
    rule_rows,
    share,
    site_rows,
    summary_cards,
)
from apps.seo.models import SeoCrawl, SeoIssue
from apps.seo.services import RuleSummary, SeoAuditReport, SiteSummary
from apps.tracking.models import Project


@pytest.mark.parametrize(
    ("details", "text"),
    [
        ({}, ""),
        ({"length": 74, "max": 60}, "74 zn., maks. 60"),
        ({"missing": 2, "total": 5}, "bez alt: 2, obrazów: 5"),
        ({"status": 301, "location": "https://x.test/a"}, "HTTP 301, → https://x.test/a"),
        ({"invalid": 1, "error": "Expecting value"}, "błędne bloki: 1, Expecting value"),
        ({"fields": "name"}, "brakuje: name"),
        ({"unknown": 1}, "unknown: 1"),
    ],
)
def test_describe_details(details, text):
    assert describe_details(details) == text


def test_issues_url_filters_project_and_rule():
    base = reverse("admin:seo_seoissue_changelist")
    assert issues_url(3) == f"{base}?page__project__id__exact=3"
    assert issues_url(3, "noindex") == f"{base}?page__project__id__exact=3&rule__exact=noindex"


def test_file_lock_is_exclusive_and_released(tmp_path):
    path = str(tmp_path / "crawl.lock")
    with file_lock(path) as first:
        assert first is True
        with file_lock(path) as second:
            assert second is False
    with file_lock(path) as again:
        assert again is True


@pytest.fixture
def report():
    """Raport w pamięci: trwający crawl, witryna bez crawla i dwie reguły."""
    running = SeoCrawl(status=SeoCrawl.Status.RUNNING, pages_crawled=5, pages_found=20)
    return SeoAuditReport(
        project=Project(pk=3, name="Sklep"),
        sites=[SiteSummary("https://a.test", 20, None, running), SiteSummary("https://b.test", 1, None, None)],
        rules=[
            RuleSummary("noindex", "Noindex", "high", "Wysoki", 4),
            RuleSummary("url_too_long", "Za długi adres", "low", "Niski", 1),
        ],
        by_severity={"high": 4, "medium": 0, "low": 1},
    )


def test_styles_cover_all_choices():
    assert set(SEVERITY_STYLES) == set(SeoIssue.Severity.values)
    assert set(CRAWL_STYLES) == set(SeoCrawl.Status.values)


@pytest.mark.parametrize(("value", "maximum", "width"), [(1, 4, 25), (4, 4, 100), (5, 4, 100), (0, 0, 0)])
def test_share(value, maximum, width):
    assert share(value, maximum) == width


def test_summary_cards(report):
    cards = summary_cards(report)
    assert [(card["value"], card["tone"]) for card in cards] == [
        (21, "primary"),
        (4, "red"),
        (0, "orange"),
        (1, "blue"),
    ]
    assert cards[1]["label"] == "Problemy - priorytet wysoki"


def test_site_rows(report):
    running, never = site_rows(report)
    assert (running["icon"], running["progress"]) == ("sync", 25)
    assert set(never) == {"site"}


def test_rule_rows(report):
    rows = rule_rows(report)
    assert [(row["tone"], row["width"]) for row in rows] == [("red", 100), ("blue", 25)]
    assert rows[0]["url"] == issues_url(3, "noindex")
