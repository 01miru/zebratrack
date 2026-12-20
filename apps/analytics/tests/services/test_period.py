from datetime import datetime, time, timedelta

import pytest
from django.utils import timezone

from apps.analytics.services import PeriodService

from ..conftest import NOW

# Momenty, w których okres przecina zmianę czasu (Europe/Warsaw: 29.03 i 25.10.2026).
DST_NOWS = [
    timezone.make_aware(datetime(2026, 4, 10, 12, 0)),
    timezone.make_aware(datetime(2026, 11, 5, 12, 0)),
]


def _local_dates(period):
    return timezone.localtime(period.start).date(), timezone.localtime(period.end).date()


def test_covers_full_local_days_including_today():
    period = PeriodService.call(7, NOW)
    first, end = _local_dates(period)
    assert end - first == timedelta(days=7)
    assert period.dates()[-1] == NOW.date()
    assert len(period.dates()) == 7


def test_previous_period_is_adjacent_and_equal():
    period = PeriodService.call(28, NOW)
    previous = period.previous()
    first, end = _local_dates(previous)
    assert previous.end == period.start
    assert previous.days == 28
    assert end - first == timedelta(days=28)


@pytest.mark.parametrize("now", DST_NOWS)
def test_period_across_dst_starts_at_local_midnight(now):
    period = PeriodService.call(28, now)
    today = timezone.localtime(now).date()
    assert period.dates()[-1] == today
    assert len(period.dates()) == 28
    assert timezone.localtime(period.start).time() == time.min
    assert timezone.localtime(period.end).time() == time.min


@pytest.mark.parametrize("now", DST_NOWS)
def test_previous_period_across_dst_starts_at_local_midnight(now):
    period = PeriodService.call(28, now)
    previous = period.previous()
    assert previous.end == period.start
    assert timezone.localtime(previous.start).time() == time.min
    assert previous.dates()[-1] == period.dates()[0] - timedelta(days=1)
    assert len(previous.dates()) == 28
