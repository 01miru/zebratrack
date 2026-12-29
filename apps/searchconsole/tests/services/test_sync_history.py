from datetime import timedelta

import pytest

from apps.searchconsole.client import SearchConsoleError
from apps.searchconsole.periods import HISTORY_DAYS
from apps.searchconsole.services import SyncHistoryService

from ..conftest import DOMAIN_SITE, ORIGIN, TODAY

LIMIT = TODAY - timedelta(days=HISTORY_DAYS)


def test_fetches_backwards_to_limit(linked, analytics, today, deadline):
    linked.update_sync(synced_from=LIMIT + timedelta(days=2), synced_origins=[ORIGIN])
    analytics.data[DOMAIN_SITE, LIMIT] = [(f"{ORIGIN}/", "buty", 1, 10)]
    assert SyncHistoryService.call(linked, deadline=deadline) == 2
    assert [day for _, day in analytics.calls] == [LIMIT + timedelta(days=1), LIMIT]
    linked.refresh_from_db()
    assert linked.history_complete


def test_time_limit_stops_before_next_day(linked, analytics, today):
    linked.update_sync(synced_from=TODAY, synced_origins=[ORIGIN])
    assert SyncHistoryService.call(linked, deadline=0) == 0
    assert analytics.calls == []


def test_error_keeps_progress(linked, analytics, today, deadline):
    linked.update_sync(synced_from=TODAY, synced_origins=[ORIGIN])
    analytics.broken[DOMAIN_SITE] = SearchConsoleError("Błąd.")
    with pytest.raises(SearchConsoleError):
        SyncHistoryService.call(linked, deadline=deadline)
    linked.refresh_from_db()
    assert linked.synced_from == TODAY
