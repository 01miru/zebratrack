import pytest

from apps.searchconsole.models import PagePerformance
from apps.searchconsole.services import Metrics, MetricsService


def test_position_is_weighted_by_impressions(add):
    add(1, 2, 10, position=1.0)
    add(2, 1, 30, position=5.0)
    metrics = MetricsService.call(PagePerformance.objects.all())
    assert metrics == Metrics(3, 40, 4.0)
    assert metrics.ctr == pytest.approx(0.075)


@pytest.mark.django_db
def test_no_rows():
    metrics = MetricsService.call(PagePerformance.objects.all())
    assert metrics == Metrics()
    assert metrics.ctr is None
