from datetime import timedelta

import pytest

from apps.searchconsole.client import SearchConsoleError
from apps.searchconsole.models import SearchConsoleProperty
from apps.searchconsole.services import SyncRecentService
from apps.tracking.models import ProjectOrigin

from ..conftest import DOMAIN_SITE, ORIGIN, PREFIX_SITE, TODAY


def days_ago(count):
    """Dzień sprzed podanej liczby dni."""
    return TODAY - timedelta(days=count)


def fetched(analytics):
    """Pobrane dni w kolejności."""
    return [day for _, day in analytics.calls]


def test_first_sync_fetches_last_days(linked, analytics, today, deadline):
    analytics.data[DOMAIN_SITE, days_ago(3)] = [(f"{ORIGIN}/", "buty", 1, 10)]
    assert SyncRecentService.call(linked, deadline=deadline) == 2
    assert fetched(analytics) == [days_ago(count) for count in range(10, 0, -1)]
    linked.refresh_from_db()
    assert (linked.synced_from, linked.synced_until) == (days_ago(10), days_ago(1))
    assert linked.synced_origins == [ORIGIN]
    assert linked.last_synced_at is not None


def test_next_sync_fills_gap_and_keeps_history(linked, analytics, today, deadline):
    linked.update_sync(synced_from=days_ago(300), synced_until=days_ago(20), synced_origins=[ORIGIN], last_error="x")
    SyncRecentService.call(linked, deadline=deadline)
    assert fetched(analytics)[0] == days_ago(19)
    linked.refresh_from_db()
    assert (linked.synced_from, linked.synced_until, linked.last_error) == (days_ago(300), days_ago(1), "")


def test_new_origin_restarts_history(linked, analytics, today, deadline):
    linked.update_sync(synced_from=days_ago(300), synced_until=days_ago(1), synced_origins=[ORIGIN])
    ProjectOrigin.objects.create(project=linked.project, origin="https://blog.sklep.example.test")
    SyncRecentService.call(linked, deadline=deadline)
    linked.refresh_from_db()
    assert linked.synced_from == days_ago(10)


def test_time_limit_leaves_sync_unfinished(linked, analytics, today):
    SyncRecentService.call(linked, deadline=0)
    linked.refresh_from_db()
    assert analytics.calls == []
    assert linked.last_synced_at is None


def test_property_duplicating_older_one_fetches_nothing(linked, analytics, today, deadline):
    duplicate = SearchConsoleProperty.objects.create(project=linked.project, site_url=PREFIX_SITE)
    assert SyncRecentService.call(duplicate, deadline=deadline) == 0
    duplicate.refresh_from_db()
    assert analytics.calls == []
    assert "inna podpięta usługa" in duplicate.last_error


def test_google_error_is_raised(linked, analytics, today, deadline):
    analytics.broken[DOMAIN_SITE] = SearchConsoleError("Błąd.")
    with pytest.raises(SearchConsoleError):
        SyncRecentService.call(linked, deadline=deadline)
    linked.refresh_from_db()
    assert linked.last_synced_at is None
