import pytest

from apps.analytics.services import TitleAuditService

pytestmark = pytest.mark.django_db


@pytest.fixture
def audit(project, period, make_pageview):
    make_pageview("a", "/a", title="")
    make_pageview("b", "/b", title="Wspólny")
    make_pageview("c", "/c?utm_source=x", title="Wspólny")
    make_pageview("d", "/d", title="Stary")
    make_pageview("e", "/d", title="Nowy")
    make_pageview("f", "/f", title="x" * 61)
    make_pageview("g", "/g", title="Za stary", days_ago=30)
    return TitleAuditService.call(project, period)


def test_counts_pages(audit):
    assert audit.pages == 5


def test_missing(audit):
    assert audit.missing == [("/a", 1)]


def test_duplicates(audit):
    assert [(d.title, d.paths, d.pageviews) for d in audit.duplicates] == [("Wspólny", ["/b", "/c"], 2)]


def test_inconsistent(audit):
    assert audit.inconsistent == [("/d", ["Nowy", "Stary"])]


def test_too_long(audit):
    assert audit.too_long == [("/f", "x" * 61)]
    assert audit.issues == 4
