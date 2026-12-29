from apps.searchconsole.models import SearchConsoleProperty
from apps.searchconsole.services import PropertyOriginsService
from apps.tracking.models import ProjectOrigin

from ..conftest import DOMAIN_SITE, ORIGIN, PREFIX_SITE

BLOG = "https://blog.sklep.example.test"


def test_returns_covered_origins(project, linked):
    ProjectOrigin.objects.create(project=project, origin=BLOG)
    ProjectOrigin.objects.create(project=project, origin="https://obcy.test")
    assert PropertyOriginsService.call(linked) == [BLOG, ORIGIN]


def test_origin_belongs_to_oldest_property(project):
    ProjectOrigin.objects.create(project=project, origin=BLOG)
    prefix = SearchConsoleProperty.objects.create(project=project, site_url=PREFIX_SITE)
    domain = SearchConsoleProperty.objects.create(project=project, site_url=DOMAIN_SITE)
    assert PropertyOriginsService.call(prefix) == [ORIGIN]
    assert PropertyOriginsService.call(domain) == [BLOG]
