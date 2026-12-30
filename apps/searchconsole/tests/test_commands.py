import io

import pytest
from django.core.management import CommandError, call_command

from apps.searchconsole.client import SearchConsoleError
from apps.seo.helpers import file_lock

from .conftest import DOMAIN_SITE


@pytest.fixture(autouse=True)
def lock_file(settings, tmp_path):
    """Blokada komendy w katalogu testu."""
    settings.GSC_SYNC_LOCK_FILE = str(tmp_path / "gsc.lock")
    return settings.GSC_SYNC_LOCK_FILE


def run(*args):
    out = io.StringIO()
    call_command("sync_search_console", *args, stdout=out)
    return out.getvalue()


def test_syncs_properties(linked, analytics, today):
    assert run() == f"{DOMAIN_SITE}: zapisano wierszy 0, sprawdzono stron 0\n"
    linked.refresh_from_db()
    assert linked.history_complete


def test_reports_failed_property(linked, analytics, today):
    analytics.broken[DOMAIN_SITE] = SearchConsoleError("Brak dostępu.")
    assert "- Brak dostępu." in run()


def test_stops_at_time_limit(linked, analytics, today):
    assert run("--max-seconds", "0") == ""


def test_skips_when_already_running(linked, analytics, lock_file):
    with file_lock(lock_file):
        assert "już działa" in run()
    assert analytics.calls == []


def test_missing_key_is_command_error(linked, today):
    with pytest.raises(CommandError, match="GSC_CREDENTIALS_FILE"):
        run()
