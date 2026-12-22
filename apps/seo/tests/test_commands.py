import io
import sys

import pytest
from django.core.management import CommandError, call_command

from apps.seo.helpers import file_lock
from apps.seo.models import SeoCrawl

from .conftest import ORIGIN, html, response

pytestmark = pytest.mark.django_db
NS = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'


@pytest.fixture
def lock_file(settings, tmp_path):
    settings.SEO_CRAWL_LOCK_FILE = str(tmp_path / "crawl.lock")
    return settings.SEO_CRAWL_LOCK_FILE


def run(*args):
    out = io.StringIO()
    call_command("crawl_seo", *args, stdout=out)
    return out.getvalue()


def test_processes_queue(lock_file, site, project):
    url = ORIGIN + "/a"
    site.pages[ORIGIN + "/sitemap.xml"] = response(
        ORIGIN + "/sitemap.xml", f"<urlset {NS}><url><loc>{url}</loc></url></urlset>", content_type="application/xml"
    )
    site.pages[url] = response(url, html())
    SeoCrawl.objects.create(project=project, origin=ORIGIN)
    output = run()
    assert SeoCrawl.objects.get().status == SeoCrawl.Status.FINISHED
    assert f"{ORIGIN}: Zakończony (1/1 stron)" in output


def test_reports_failed_crawl(lock_file, site, project):
    SeoCrawl.objects.create(project=project, origin=ORIGIN)
    assert "Nieudany (0/0 stron) - Nie znaleziono adresów" in run()


def test_stops_at_time_limit_leaving_crawl_running(lock_file, site, project):
    SeoCrawl.objects.create(project=project, origin=ORIGIN)
    assert run("--max-seconds", "0") == ""
    assert SeoCrawl.objects.get().status == SeoCrawl.Status.QUEUED


def test_skips_when_already_running(lock_file, site, project):
    SeoCrawl.objects.create(project=project, origin=ORIGIN)
    with file_lock(lock_file):
        assert "już działa" in run()
    assert SeoCrawl.objects.get().status == SeoCrawl.Status.QUEUED
    assert site.requested == []


@pytest.mark.parametrize("module", ["extruct", "lxml.html"])
def test_missing_parser_library_stops_before_crawling(lock_file, site, project, monkeypatch, module):
    SeoCrawl.objects.create(project=project, origin=ORIGIN)
    monkeypatch.setitem(sys.modules, module, None)
    with pytest.raises(CommandError, match=r"requirements\.txt"):
        run()
    assert SeoCrawl.objects.get().status == SeoCrawl.Status.QUEUED
    assert site.requested == []


def test_schedules_due_crawls(lock_file, site, project, monkeypatch):
    from django.utils import timezone

    SeoCrawl.objects.create(
        project=project, origin=ORIGIN, status="finished", finished_at=timezone.now().replace(year=2020)
    )
    output = run()
    assert "Dodano do kolejki crawle cykliczne: 1." in output
    assert SeoCrawl.objects.filter(trigger="scheduled").count() == 1
