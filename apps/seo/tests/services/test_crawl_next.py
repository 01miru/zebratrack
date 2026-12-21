import pytest

from apps.seo.models import SeoCrawl
from apps.seo.services import NextCrawlService

from ..conftest import ORIGIN, OTHER_ORIGIN

pytestmark = pytest.mark.django_db


def test_empty_queue():
    assert NextCrawlService.call() is None


def test_takes_oldest_queued_and_marks_running(project):
    first = SeoCrawl.objects.create(project=project, origin=ORIGIN)
    SeoCrawl.objects.create(project=project, origin=OTHER_ORIGIN)
    crawl = NextCrawlService.call()
    assert crawl == first
    first.refresh_from_db()
    assert first.status == SeoCrawl.Status.RUNNING
    assert first.started_at is not None


def test_resumes_running_crawl_first(project):
    SeoCrawl.objects.create(project=project, origin=ORIGIN)
    running = SeoCrawl.objects.create(project=project, origin=OTHER_ORIGIN, status=SeoCrawl.Status.RUNNING)
    assert NextCrawlService.call() == running


def test_skips_finished_and_inactive_projects(project):
    SeoCrawl.objects.create(project=project, origin=ORIGIN, status=SeoCrawl.Status.FINISHED)
    SeoCrawl.objects.create(project=project, origin=OTHER_ORIGIN)
    project.is_active = False
    project.save()
    assert NextCrawlService.call() is None
