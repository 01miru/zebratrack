from apps.searchconsole.services import ImportLinksService, LinkReportService, link_report
from apps.tracking.models import Project


def test_returns_imports_with_top_rows(project, linked, monkeypatch):
    monkeypatch.setattr(link_report, "TOP_LIMIT", 1)
    ImportLinksService.call(linked, "latest", b"https://a.pl/\nhttps://b.pl/")
    ImportLinksService.call(linked, "sites", b"b.pl,2,1\na.pl,1,1")
    summaries = LinkReportService.call(project)
    assert [(item.link_import.kind, [row.value for row in item.rows]) for item in summaries] == [
        ("sites", ["b.pl"]),
        ("latest", ["https://a.pl/"]),
    ]


def test_other_project_is_empty(linked):
    ImportLinksService.call(linked, "sites", b"a.pl,1,1")
    assert LinkReportService.call(Project.objects.create(name="Inny")) == []
