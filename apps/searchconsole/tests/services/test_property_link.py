import pytest

from apps.searchconsole.client import SearchConsoleError, Site
from apps.searchconsole.models import SearchConsoleProperty
from apps.searchconsole.services import LinkPropertyService, PropertyLinkError

from ..conftest import DOMAIN_SITE, FOREIGN_SITE


def test_links_property(project, google):
    linked = LinkPropertyService.call(project, DOMAIN_SITE)
    assert (linked.project, linked.site_url) == (project, DOMAIN_SITE)


def test_linking_again_returns_existing(project, linked, google):
    assert LinkPropertyService.call(project, DOMAIN_SITE) == linked
    assert SearchConsoleProperty.objects.count() == 1


def test_rejects_property_of_other_site(project, google):
    with pytest.raises(PropertyLinkError, match="nie obejmuje"):
        LinkPropertyService.call(project, FOREIGN_SITE)


@pytest.mark.parametrize("sites", [[], [Site(DOMAIN_SITE, "siteUnverifiedUser")]])
def test_rejects_property_without_access(project, google, sites):
    google[:] = sites
    with pytest.raises(PropertyLinkError, match="nie ma dostępu"):
        LinkPropertyService.call(project, DOMAIN_SITE)


def test_google_error_links_nothing(project, google_error):
    with pytest.raises(SearchConsoleError):
        LinkPropertyService.call(project, DOMAIN_SITE)
    assert not SearchConsoleProperty.objects.exists()
