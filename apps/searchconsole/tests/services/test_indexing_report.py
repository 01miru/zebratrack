from datetime import timedelta

from apps.searchconsole.services import IndexingReason, IndexingReportService


def test_report(project, add_page):
    add_page("/a", indexed=True, state="Zindeksowana")
    add_page("/b", indexed=True, state="Zindeksowana")
    add_page("/c", indexed=True, state="Zindeksowana")
    add_page("/d", indexed=False, state="Strona z przekierowaniem")
    add_page("/e", indexed=False, state="Nie znaleziono (404)")
    add_page("/f", indexed=False, state="Nie znaleziono (404)")
    add_page("/bez-wyniku", age=timedelta())
    add_page("/niesprawdzona")
    add_page("/usunieta", indexed=False, state="Nie znaleziono (404)", removed=True)
    report = IndexingReportService.call(project)
    assert (report.total, report.indexed, report.not_indexed, report.unknown) == (8, 3, 3, 2)
    assert report.reasons == [
        IndexingReason("Nie znaleziono (404)", False, 2),
        IndexingReason("Strona z przekierowaniem", False, 1),
        IndexingReason("Zindeksowana", True, 3),
    ]
    assert report.last_inspected is not None


def test_project_without_pages(project):
    report = IndexingReportService.call(project)
    assert (report.total, report.reasons, report.last_inspected) == (0, [], None)
