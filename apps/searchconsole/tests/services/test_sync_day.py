import pytest

from apps.searchconsole.models import PagePerformance, QueryPerformance, SearchConsoleProperty
from apps.searchconsole.services import PropertyRemovedError, SyncDayService

from ..conftest import DOMAIN_SITE, ORIGIN, TODAY

PAGE = f"{ORIGIN}/buty"


def test_saves_pages_and_queries(linked, analytics):
    analytics.data[DOMAIN_SITE, TODAY] = [(PAGE, "buty\x00 zimowe", 3, 40)]
    assert SyncDayService.call(linked, TODAY, [ORIGIN]) == 2
    page = PagePerformance.objects.get()
    assert (page.property, page.date, page.page) == (linked, TODAY, PAGE)
    assert (page.clicks, page.impressions, page.position) == (3, 40, 2.5)
    query = QueryPerformance.objects.get()
    assert (query.page, query.query, query.clicks, query.impressions) == (PAGE, "buty zimowe", 3, 40)


def test_skips_pages_of_other_origins(linked, analytics):
    analytics.data[DOMAIN_SITE, TODAY] = [("https://blog.sklep.example.test/", "blog", 1, 5)]
    assert SyncDayService.call(linked, TODAY, [ORIGIN]) == 0
    assert not PagePerformance.objects.exists()


def test_repeated_sync_replaces_day(linked, analytics):
    analytics.data[DOMAIN_SITE, TODAY] = [(PAGE, "buty", 1, 10)]
    SyncDayService.call(linked, TODAY, [ORIGIN])
    analytics.data[DOMAIN_SITE, TODAY] = [(PAGE, "buty", 2, 20)]
    SyncDayService.call(linked, TODAY, [ORIGIN])
    assert PagePerformance.objects.get().clicks == 2
    assert QueryPerformance.objects.get().impressions == 20


def test_empty_answer_keeps_saved_day(linked, analytics):
    analytics.data[DOMAIN_SITE, TODAY] = [(PAGE, "buty", 1, 10)]
    SyncDayService.call(linked, TODAY, [ORIGIN])
    analytics.data.clear()
    assert SyncDayService.call(linked, TODAY, [ORIGIN]) == 0
    assert PagePerformance.objects.count() == 1


def test_property_unlinked_during_sync(linked, analytics):
    analytics.data[DOMAIN_SITE, TODAY] = [(PAGE, "buty", 1, 10)]
    SearchConsoleProperty.objects.all().delete()
    with pytest.raises(PropertyRemovedError):
        SyncDayService.call(linked, TODAY, [ORIGIN])
    assert not PagePerformance.objects.exists()
