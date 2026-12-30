from apps.searchconsole.models import QueryPerformance
from apps.searchconsole.services import Metrics, TopPerformanceService


def test_ranking_with_previous_period(add):
    add(1, 1, 10, query="buty")
    add(2, 1, 20, query="buty", page="/inna")
    add(1, 0, 90, query="kapcie")
    add(1, 0, 5, query="sandały")
    old = add(50, 4, 40, query="buty")
    current = QueryPerformance.objects.exclude(pk=old.pk)
    rows = TopPerformanceService.call("query", current, QueryPerformance.objects.filter(pk=old.pk), limit=2)
    assert [(row.key, row.current.clicks, row.current.impressions) for row in rows] == [
        ("buty", 2, 30),
        ("kapcie", 0, 90),
    ]
    assert [row.previous for row in rows] == [Metrics(4, 40, 5.0), None]


def test_without_comparison(add):
    add(1, 1, 10, query="buty")
    [row] = TopPerformanceService.call("query", QueryPerformance.objects.all(), None)
    assert row.previous is None
