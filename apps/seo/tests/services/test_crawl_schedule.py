from datetime import datetime, timedelta

import pytest
from django.utils import timezone

from apps.seo.models import SeoCrawl
from apps.seo.services import ScheduleCrawlsService
from apps.tracking.models import ProjectOrigin

from ..conftest import ORIGIN, OTHER_ORIGIN

pytestmark = pytest.mark.django_db
NOW = timezone.make_aware(datetime(2026, 12, 21, 12, 0))
INTERVAL = timedelta(days=7)


@pytest.fixture
def finished(project):
    """Fabryka zakończonych crawli witryny `origin` sprzed `days` dni."""

    def make(origin=ORIGIN, days=8, status=SeoCrawl.Status.FINISHED, **fields):
        return SeoCrawl.objects.create(
            project=fields.pop("project", project),
            origin=origin,
            status=status,
            finished_at=NOW - timedelta(days=days),
            **fields,
        )

    return make


def schedule():
    return ScheduleCrawlsService.call(now=NOW, interval=INTERVAL)


def test_queues_sites_with_old_last_crawl(finished):
    finished(days=8)
    finished(days=30)
    crawls = schedule()
    assert [(crawl.origin, crawl.trigger, crawl.status) for crawl in crawls] == [(ORIGIN, "scheduled", "queued")]


def test_failed_crawl_also_counts(finished):
    finished(days=8, status=SeoCrawl.Status.FAILED)
    assert len(schedule()) == 1


def test_skips_recent_crawls(finished):
    finished(days=8)
    finished(days=2)
    assert schedule() == []


def test_skips_sites_never_audited(finished):
    assert schedule() == []
    finished(origin=OTHER_ORIGIN, days=1)
    assert schedule() == []


def test_skips_sites_with_pending_crawl(finished, project):
    finished(days=8)
    SeoCrawl.objects.create(project=project, origin=ORIGIN)
    assert schedule() == []


def test_skips_inactive_projects_and_removed_origins(finished, project):
    finished(days=8)
    finished(origin=OTHER_ORIGIN, days=8)
    ProjectOrigin.objects.filter(origin=OTHER_ORIGIN).delete()
    project.is_active = False
    project.save()
    assert schedule() == []
