import pytest
from django.urls import reverse

pytestmark = pytest.mark.django_db
URL = reverse("searchconsole:indexing")


def test_shows_report(admin_client, project, add_page):
    add_page("/", indexed=False, state="Strona z przekierowaniem")
    content = admin_client.get(URL, {"project": project.pk}).content.decode()
    assert "Strona z przekierowaniem" in content
    assert "Lista stron niezindeksowanych" in content


def test_without_pages_links_to_audit(admin_client, project):
    assert f"{reverse('seo_panel:audit')}?project={project.pk}" in admin_client.get(URL).content.decode()


def test_unchecked_pages(admin_client, add_page):
    add_page("/")
    assert "czekają na sprawdzenie" in admin_client.get(URL).content.decode()


def test_renders_without_projects(admin_client):
    assert "Brak projektów" in admin_client.get(URL).content.decode()


def test_permissions(client, staff, add_page):
    add_page("/", indexed=True, state="Zindeksowana")
    assert client.get(URL).status_code == 403
    staff("view_project")
    response = client.get(URL)
    assert response.status_code == 200
    assert "Lista stron niezindeksowanych" not in response.content.decode()
