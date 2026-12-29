from datetime import timedelta

from apps.searchconsole.services import Metrics, PerformanceReportService
from apps.tracking.models import Project

from ..conftest import ORIGIN, TODAY


def test_summary_and_comparison(project, add):
    add(1, 2, 20)
    add(7, 1, 10, page="/buty")
    add(8, 5, 50)
    add(15, 9, 90)
    report = PerformanceReportService.call(project, 7)
    assert report.summary == Metrics(3, 30, 5.0)
    assert report.previous == Metrics(5, 50, 5.0)
    assert [row.key for row in report.pages] == [f"{ORIGIN}/", f"{ORIGIN}/buty"]
    assert report.daily[0] == (TODAY - timedelta(days=7), 1, 10)
    assert report.daily[1] == (TODAY - timedelta(days=6), 0, 0)
    assert len(report.daily) == 7


def test_page_filter(project, add):
    add(1, 2, 20)
    add(1, 1, 10, page="/buty")
    add(1, 1, 8, page="/buty", query="buty")
    add(1, 2, 20, query="sklep")
    report = PerformanceReportService.call(project, 7, f"{ORIGIN}/buty")
    assert report.summary.impressions == 10
    assert [row.key for row in report.queries] == ["buty"]
    assert report.pages == []


def test_no_comparison_until_history_is_fetched(project, linked, add):
    add(1, 2, 20)
    linked.update_sync(synced_from=TODAY - timedelta(days=13))
    assert PerformanceReportService.call(project, 7).previous is None
    linked.update_sync(synced_from=TODAY - timedelta(days=14))
    assert PerformanceReportService.call(project, 7).previous == Metrics()


def test_other_project_has_no_data(add):
    add(1, 2, 20)
    report = PerformanceReportService.call(Project.objects.create(name="Inny"), 7)
    assert report.period is None
