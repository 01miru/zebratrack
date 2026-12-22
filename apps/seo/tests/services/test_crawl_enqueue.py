import pytest

from apps.seo.models import SeoCrawl
from apps.seo.services import CrawlOriginError, EnqueueCrawlService

from ..conftest import ORIGIN

pytestmark = pytest.mark.django_db


def test_queues_crawl(project):
    crawl = EnqueueCrawlService.call(project, ORIGIN)
    assert (crawl.project, crawl.origin, crawl.status, crawl.trigger) == (project, ORIGIN, "queued", "manual")


@pytest.mark.parametrize("status", [SeoCrawl.Status.QUEUED, SeoCrawl.Status.RUNNING])
def test_returns_pending_crawl_instead_of_duplicate(project, status):
    pending = SeoCrawl.objects.create(project=project, origin=ORIGIN, status=status)
    assert EnqueueCrawlService.call(project, ORIGIN) == pending
    assert SeoCrawl.objects.count() == 1


def test_queues_again_after_finished_crawl(project):
    SeoCrawl.objects.create(project=project, origin=ORIGIN, status=SeoCrawl.Status.FINISHED)
    EnqueueCrawlService.call(project, ORIGIN, trigger=SeoCrawl.Trigger.SCHEDULED)
    assert SeoCrawl.objects.filter(status="queued", trigger="scheduled").count() == 1


def test_rejects_origin_outside_project(project, other_project):
    with pytest.raises(CrawlOriginError):
        EnqueueCrawlService.call(other_project, ORIGIN)
    with pytest.raises(CrawlOriginError):
        EnqueueCrawlService.call(project, "https://obcy.example.test")


def test_rejects_inactive_project(project):
    project.is_active = False
    project.save()
    with pytest.raises(CrawlOriginError):
        EnqueueCrawlService.call(project, ORIGIN)
