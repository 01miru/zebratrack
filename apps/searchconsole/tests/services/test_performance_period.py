from datetime import date

from apps.searchconsole.services import PerformancePeriod, PerformancePeriodService


def test_period_ends_on_last_day_with_data(project, add):
    add(3, 1, 10)
    add(5, 1, 10)
    assert PerformancePeriodService.call(project, 7) == PerformancePeriod(date(2026, 12, 20), date(2026, 12, 26))


def test_project_without_data(project):
    assert PerformancePeriodService.call(project, 7) is None


def test_previous_period_is_adjacent():
    period = PerformancePeriod(date(2026, 12, 20), date(2026, 12, 26))
    assert period.previous() == PerformancePeriod(date(2026, 12, 13), date(2026, 12, 19))
    assert (period.days, len(period.dates()), period.dates()[-1]) == (7, 7, period.end)
