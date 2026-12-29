import pytest
from django.urls import reverse

from apps.searchconsole.models import SearchConsoleProperty

from ..conftest import DOMAIN_SITE, FOREIGN_SITE

pytestmark = pytest.mark.django_db


@pytest.fixture
def url(project):
    """Adres podpięcia usługi do projektu."""
    return reverse("searchconsole:link", args=[project.pk])


def test_links_and_redirects(admin_client, project, google, url):
    response = admin_client.post(url, {"site_url": DOMAIN_SITE}, follow=True)
    assert response.redirect_chain == [(f"{reverse('searchconsole:properties')}?project={project.pk}", 302)]
    assert SearchConsoleProperty.objects.get().site_url == DOMAIN_SITE
    assert "została podpięta" in response.content.decode()


def test_rejected_property_shows_error(admin_client, google, url):
    response = admin_client.post(url, {"site_url": FOREIGN_SITE}, follow=True)
    assert "nie obejmuje żadnej witryny" in response.content.decode()


def test_google_error_is_shown(admin_client, google_error, url):
    response = admin_client.post(url, {"site_url": DOMAIN_SITE}, follow=True)
    assert "Google nie odpowiada." in response.content.decode()


def test_unknown_project_is_not_found(admin_client):
    assert admin_client.post(reverse("searchconsole:link", args=[999])).status_code == 404


def test_get_not_allowed(admin_client, url):
    assert admin_client.get(url).status_code == 405


def test_requires_add_permission(client, staff, google, url):
    assert client.post(url, {"site_url": DOMAIN_SITE}).status_code == 403
    staff("add_searchconsoleproperty")
    assert client.post(url, {"site_url": DOMAIN_SITE}).status_code == 302
