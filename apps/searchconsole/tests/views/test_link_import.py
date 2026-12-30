import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.searchconsole.models import LinkImport

pytestmark = pytest.mark.django_db


@pytest.fixture
def url(project):
    """Adres importu linków projektu."""
    return reverse("searchconsole:link_import", args=[project.pk])


@pytest.fixture
def data(linked):
    """Funkcja zwracająca dane formularza z plikiem o podanej treści."""
    return lambda content: {"property": linked.pk, "kind": "sites", "file": SimpleUploadedFile("l.csv", content)}


def test_imports_and_redirects(admin_client, project, url, data):
    response = admin_client.post(url, data(b"blog.pl,3,1"), follow=True)
    assert response.redirect_chain == [(f"{reverse('searchconsole:links')}?project={project.pk}", 302)]
    assert "zaimportowano wierszy: 1." in response.content.decode()
    assert LinkImport.objects.get().row_count == 1


def test_invalid_file_shows_error(admin_client, url, data):
    assert "nie zawiera danych" in admin_client.post(url, data(b"xyz"), follow=True).content.decode()


def test_missing_file_shows_error(admin_client, linked, url):
    response = admin_client.post(url, {"property": linked.pk, "kind": "sites"}, follow=True)
    assert "To pole jest wymagane" in response.content.decode()


def test_unknown_project_is_not_found(admin_client):
    assert admin_client.post(reverse("searchconsole:link_import", args=[999])).status_code == 404


def test_get_not_allowed(admin_client, url):
    assert admin_client.get(url).status_code == 405


def test_requires_add_permission(client, staff, url, data):
    assert client.post(url, data(b"blog.pl,3,1")).status_code == 403
    staff("add_linkimport")
    assert client.post(url, data(b"blog.pl,3,1")).status_code == 302
    assert LinkImport.objects.exists()
