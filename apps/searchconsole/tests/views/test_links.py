import pytest
from django.urls import reverse

from apps.searchconsole.models import LinkImport, LinkRow

pytestmark = pytest.mark.django_db
URL = reverse("searchconsole:links")


def test_shows_links_and_form(admin_client, project, linked):
    link_import = LinkImport.objects.create(property=linked, kind="sites", row_count=1)
    LinkRow.objects.create(link_import=link_import, value="blog.pl", links=3, related=1)
    content = admin_client.get(URL, {"project": project.pk}).content.decode()
    assert "blog.pl" in content
    assert 'enctype="multipart/form-data"' in content
    assert reverse("searchconsole:link_import", args=[project.pk]) in content


def test_empty_states(admin_client, project):
    assert "nie ma podpiętej usługi" in admin_client.get(URL).content.decode()


def test_without_imports(admin_client, linked):
    assert "Nie zaimportowano jeszcze" in admin_client.get(URL).content.decode()


def test_renders_without_projects(admin_client):
    assert "Brak projektów" in admin_client.get(URL).content.decode()


def test_permissions(client, staff, linked):
    assert client.get(URL).status_code == 403
    staff("view_project")
    response = client.get(URL)
    assert response.status_code == 200
    assert "multipart/form-data" not in response.content.decode()
