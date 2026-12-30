from datetime import date, timedelta

import pytest
from django.db import IntegrityError

from apps.searchconsole.models import (
    LinkImport,
    LinkRow,
    PagePerformance,
    QueryPerformance,
    SearchConsoleProperty,
)
from apps.searchconsole.periods import HISTORY_DAYS


def test_str_is_site_url(linked):
    assert str(linked) == linked.site_url


def test_property_is_unique_in_project(linked):
    with pytest.raises(IntegrityError):
        SearchConsoleProperty.objects.create(project=linked.project, site_url=linked.site_url)


@pytest.mark.parametrize(("age", "complete"), [(None, False), (HISTORY_DAYS - 1, False), (HISTORY_DAYS, True)])
def test_history_complete(today, age, complete):
    synced_from = None if age is None else today - timedelta(days=age)
    assert SearchConsoleProperty(synced_from=synced_from).history_complete is complete


def test_update_sync_after_unlinking_is_ignored(linked):
    SearchConsoleProperty.objects.all().delete()
    linked.update_sync(last_error="x")
    assert not SearchConsoleProperty.objects.exists()


def test_performance_str():
    day = date(2026, 12, 1)
    assert str(PagePerformance(date=day, page="https://a.pl/")) == "2026-12-01 https://a.pl/"
    assert str(QueryPerformance(date=day, page="https://a.pl/", query="buty")) == "2026-12-01 buty https://a.pl/"


def test_link_and_inspection_str(linked, add_page):
    link_import = LinkImport(property=linked, kind=LinkImport.Kind.SITES)
    assert str(link_import) == f"{linked.site_url} - Linki zewnętrzne: najczęściej linkujące witryny"
    assert str(LinkRow(value="blog.pl")) == "blog.pl"
    page = add_page("/", indexed=True)
    assert str(page.inspection) == page.url
