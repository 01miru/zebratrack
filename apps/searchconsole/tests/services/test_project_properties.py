from apps.searchconsole.client import Site
from apps.searchconsole.services import ProjectPropertiesService

from ..conftest import DOMAIN_SITE, EMAIL, PREFIX_SITE


def test_offers_only_sites_covering_project_origins(project, google):
    result = ProjectPropertiesService.call(project)
    assert [site.site_url for site in result.available] == [PREFIX_SITE, DOMAIN_SITE]
    assert result.account_email == EMAIL
    assert result.error == ""


def test_linked_site_is_not_offered_again(project, linked, google):
    result = ProjectPropertiesService.call(project)
    assert [(item.property, item.site) for item in result.linked] == [(linked, google[0])]
    assert [site.site_url for site in result.available] == [PREFIX_SITE]


def test_unverified_site_has_no_access(project, linked, google):
    google[:] = [Site(DOMAIN_SITE, "siteUnverifiedUser")]
    result = ProjectPropertiesService.call(project)
    assert result.linked[0].site is None
    assert result.available == []


def test_google_error_keeps_linked_properties(project, linked, google_error):
    result = ProjectPropertiesService.call(project)
    assert result.error == "Google nie odpowiada."
    assert [item.property for item in result.linked] == [linked]
