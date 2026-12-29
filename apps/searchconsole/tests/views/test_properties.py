import pytest
from django.urls import reverse
from django.utils import timezone

from ..conftest import DOMAIN_SITE, EMAIL, FOREIGN_SITE, PREFIX_SITE

pytestmark = pytest.mark.django_db
URL = reverse("searchconsole:properties")


def test_shows_linked_and_available(admin_client, project, linked, google):
    content = admin_client.get(URL, {"project": project.pk}).content.decode()
    assert reverse("searchconsole:unlink", args=[project.pk, linked.pk]) in content
    assert f'name="site_url" value="{PREFIX_SITE}"' in content
    assert f'name="site_url" value="{DOMAIN_SITE}"' not in content
    assert FOREIGN_SITE not in content
    assert EMAIL in content


def test_shows_google_error(admin_client, project, linked, google_error):
    content = admin_client.get(URL, {"project": project.pk}).content.decode()
    assert "Google nie odpowiada." in content
    assert linked.site_url in content


def test_unconfigured_integration_renders(admin_client, project):
    assert "GSC_CREDENTIALS_FILE" in admin_client.get(URL).content.decode()


def test_renders_without_projects(admin_client):
    assert "Brak projektów" in admin_client.get(URL).content.decode()


def test_requires_view_permission(client, staff, project, google):
    assert client.get(URL).status_code == 403
    staff("view_searchconsoleproperty")
    response = client.get(URL)
    assert response.status_code == 200
    assert PREFIX_SITE not in response.content.decode()


def test_anonymous_redirected_to_login(client):
    assert reverse("admin:login") in client.get(URL)["Location"]


def test_project_page_links_to_integration(admin_client, project):
    response = admin_client.get(reverse("admin:tracking_project_change", args=[project.pk]))
    assert f"{URL}?project={project.pk}" in response.content.decode()


def test_shows_sync_state(admin_client, project, linked, google):
    assert "Czeka na pierwszą synchronizację" in admin_client.get(URL).content.decode()
    linked.update_sync(last_synced_at=timezone.now(), synced_from=timezone.localdate(), last_error="Błąd Google.")
    content = admin_client.get(URL).content.decode()
    assert "Ostatnia synchronizacja" in content
    assert "pobieranie trwa" in content
    assert "Błąd Google." in content
