from datetime import UTC, date, datetime

import pytest

from apps.searchconsole import periods


@pytest.mark.parametrize(("hour", "expected"), [(7, date(2026, 12, 28)), (9, date(2026, 12, 29))])
def test_google_today_uses_pacific_time(monkeypatch, hour, expected):
    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 29, hour, tzinfo=UTC).astimezone(tz)

    monkeypatch.setattr(periods, "datetime", FixedDatetime)
    assert periods.google_today() == expected


def test_ranges(today):
    assert periods.recent_start() == date(2026, 12, 19)
    assert periods.history_start() == date(2025, 8, 30)
