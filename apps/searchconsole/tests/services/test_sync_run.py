from datetime import timedelta

import pytest
from django.utils import timezone

from apps.searchconsole.client import NotConfiguredError, SearchConsoleError
from apps.searchconsole.models import SearchConsoleProperty
from apps.searchconsole.services import RunSyncService
from apps.tracking.models import Project, ProjectOrigin

from ..conftest import DOMAIN_SITE, ORIGIN, TODAY

OTHER_SITE = "sc-domain:inny.test"


@pytest.fixture
def other(db):
    """Usługa innego projektu."""
    project = Project.objects.create(name="Inny")
    ProjectOrigin.objects.create(project=project, origin="https://inny.test")
    return SearchConsoleProperty.objects.create(project=project, site_url=OTHER_SITE)


def test_fetches_recent_days_and_whole_history(linked, analytics, today, deadline):
    analytics.data[DOMAIN_SITE, TODAY - timedelta(days=100)] = [(f"{ORIGIN}/", "buty", 1, 10)]
    [outcome] = RunSyncService.call(deadline=deadline)
    assert (outcome.property, outcome.rows, outcome.error) == (linked, 2, "")
    linked.refresh_from_db()
    assert linked.history_complete


def test_recently_synced_property_is_skipped(linked, analytics, today, deadline):
    RunSyncService.call(deadline=deadline)
    analytics.calls.clear()
    assert RunSyncService.call(deadline=deadline) == []
    linked.update_sync(last_synced_at=timezone.now() - timedelta(hours=21))
    RunSyncService.call(deadline=deadline)
    assert len(analytics.calls) == 10


@pytest.mark.parametrize(
    ("error", "message"),
    [(SearchConsoleError("Brak dostępu."), "Brak dostępu."), (KeyError("clicks"), "Nieoczekiwany błąd")],
)
def test_failure_does_not_stop_other_properties(linked, other, analytics, today, deadline, error, message):
    analytics.broken[DOMAIN_SITE] = error
    outcomes = RunSyncService.call(deadline=deadline)
    assert [bool(outcome.error) for outcome in outcomes] == [True, False]
    linked.refresh_from_db()
    other.refresh_from_db()
    assert message in linked.last_error
    assert other.history_complete


def test_inactive_project_is_skipped(linked, analytics, today, deadline):
    Project.objects.update(is_active=False)
    assert RunSyncService.call(deadline=deadline) == []


def test_missing_key_stops_sync(linked, analytics, today, deadline):
    analytics.broken[DOMAIN_SITE] = NotConfiguredError("Brak klucza.")
    with pytest.raises(NotConfiguredError):
        RunSyncService.call(deadline=deadline)


def test_no_time_left(linked, analytics, today):
    assert RunSyncService.call(deadline=0) == []


def test_inspects_pages_of_synced_property(linked, analytics, inspector, add_page, today, deadline):
    add_page("/")
    [outcome] = RunSyncService.call(deadline=deadline)
    assert outcome.inspected == 1
    assert RunSyncService.call(deadline=deadline) == []


def test_failed_property_is_not_inspected(linked, analytics, inspector, add_page, today, deadline):
    add_page("/")
    analytics.broken[DOMAIN_SITE] = SearchConsoleError("Brak dostępu.")
    RunSyncService.call(deadline=deadline)
    assert inspector.calls == []


def test_inspection_failure_is_saved(linked, analytics, inspector, add_page, today, deadline):
    page = add_page("/")
    inspector.broken[page.url] = SearchConsoleError("Limit.", 429)
    [outcome] = RunSyncService.call(deadline=deadline)
    linked.refresh_from_db()
    assert (outcome.error, linked.last_error) == ("Limit.", "Limit.")
