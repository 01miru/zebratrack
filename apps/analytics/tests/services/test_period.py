from datetime import timedelta

from apps.analytics.services import PeriodService

from ..conftest import NOW


def test_covers_full_local_days_including_today():
    period = PeriodService.call(7, NOW)
    assert period.end - period.start == timedelta(days=7)
    assert period.dates()[-1] == NOW.date()
    assert len(period.dates()) == 7


def test_previous_period_is_adjacent_and_equal():
    period = PeriodService.call(28, NOW)
    previous = period.previous()
    assert previous.end == period.start
    assert previous.days == 28
    assert previous.end - previous.start == timedelta(days=28)
