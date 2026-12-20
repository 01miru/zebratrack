from datetime import date

import pytest

from apps.analytics.channels import Channel
from apps.analytics.services import PeriodService, SessionEntry

from ..conftest import NOW


@pytest.fixture
def period():
    """Okres 7 dni kończący się w dniu NOW."""
    return PeriodService.call(7, NOW)


@pytest.fixture
def sessions():
    """Fabryka słownika sesji bez bazy: sessions(SessionEntry, ...) lub skrót entry(...)."""

    def make(*entries):
        return {entry.session_id: entry for entry in entries}

    return make


@pytest.fixture
def entry():
    """Fabryka SessionEntry z rozsądnymi domyślnymi wartościami."""

    def make(session_id, path="/", *, channel=Channel.DIRECT, host="", title="T", day=date(2026, 12, 19), pageviews=1):
        return SessionEntry(session_id, path, title, channel, host, day, pageviews)

    return make
