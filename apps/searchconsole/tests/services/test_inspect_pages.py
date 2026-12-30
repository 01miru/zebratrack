from datetime import timedelta

import pytest

from apps.searchconsole.client import Inspection, NotConfiguredError, SearchConsoleError
from apps.searchconsole.models import UrlInspection
from apps.searchconsole.services import InspectPagesService, inspect_pages

from ..conftest import ORIGIN


@pytest.fixture
def synced(linked):
    """Usługa po pierwszej synchronizacji."""
    linked.update_sync(synced_origins=[ORIGIN])
    return linked


def test_saves_result(synced, inspector, add_page, deadline):
    page = add_page("/buty")
    inspector.result = Inspection(False, "Strona z przekierowaniem", google_canonical=f"{ORIGIN}/")
    assert InspectPagesService.call(synced, deadline=deadline) == 1
    inspection = UrlInspection.objects.get()
    assert (inspection.page, inspection.is_indexed) == (page, False)
    assert inspection.coverage_state == "Strona z przekierowaniem"
    assert inspection.google_canonical == f"{ORIGIN}/"


def test_checks_new_pages_first_then_oldest(synced, inspector, add_page, deadline):
    add_page("/swieza", indexed=True, age=timedelta(days=6))
    add_page("/stara", indexed=True, age=timedelta(days=8))
    add_page("/najstarsza", indexed=True, age=timedelta(days=30))
    add_page("/nowa")
    add_page("/usunieta", removed=True)
    InspectPagesService.call(synced, deadline=deadline)
    assert inspector.calls == [f"{ORIGIN}{path}" for path in ("/nowa", "/najstarsza", "/stara")]


def test_pages_of_other_origins_are_skipped(linked, inspector, add_page, deadline):
    add_page("/")
    linked.update_sync(synced_origins=["https://blog.sklep.example.test"])
    assert InspectPagesService.call(linked, deadline=deadline) == 0


def test_daily_limit(synced, inspector, add_page, deadline, monkeypatch):
    monkeypatch.setattr(inspect_pages, "DAILY_LIMIT", 2)
    add_page("/dzis", indexed=True)
    add_page("/a")
    add_page("/b")
    assert InspectPagesService.call(synced, deadline=deadline) == 1
    assert InspectPagesService.call(synced, deadline=deadline) == 0


def test_time_limit(synced, inspector, add_page):
    add_page("/")
    assert InspectPagesService.call(synced, deadline=0) == 0


def test_rejected_page_does_not_block_others(synced, inspector, add_page, deadline):
    bad = add_page("/zla", indexed=True, state="Zindeksowana", age=timedelta(days=9))
    add_page("/dobra", indexed=True, age=timedelta(days=8))
    inspector.broken[bad.url] = SearchConsoleError("Błąd.", 400)
    assert InspectPagesService.call(synced, deadline=deadline) == 1
    bad.inspection.refresh_from_db()
    assert bad.inspection.coverage_state == "Zindeksowana"
    assert InspectPagesService.call(synced, deadline=deadline) == 0


@pytest.mark.parametrize("error", [SearchConsoleError("Limit.", 429), NotConfiguredError("Brak klucza.")])
def test_property_error_stops_immediately(synced, inspector, add_page, deadline, error):
    pages = [add_page("/a"), add_page("/b")]
    inspector.broken = {page.url: error for page in pages}
    with pytest.raises(SearchConsoleError):
        InspectPagesService.call(synced, deadline=deadline)
    assert len(inspector.calls) == 1
    assert not UrlInspection.objects.exists()


def test_repeated_failures_stop(synced, inspector, add_page, deadline):
    pages = [add_page(f"/{number}") for number in range(5)]
    inspector.broken = {page.url: SearchConsoleError("Brak sieci.") for page in pages}
    with pytest.raises(SearchConsoleError):
        InspectPagesService.call(synced, deadline=deadline)
    assert len(inspector.calls) == 3


def test_success_clears_previous_error(synced, inspector, add_page, deadline):
    synced.update_sync(last_error="Limit.")
    add_page("/")
    InspectPagesService.call(synced, deadline=deadline)
    synced.refresh_from_db()
    assert synced.last_error == ""
