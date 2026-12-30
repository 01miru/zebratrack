from datetime import timedelta

import pytest
from django.urls import reverse

from apps.searchconsole.models import PagePerformance, QueryPerformance

from ..conftest import ORIGIN, TODAY

pytestmark = pytest.mark.django_db
URL = reverse("searchconsole:performance")
PAGE = f"{ORIGIN}/buty"


@pytest.fixture
def data(linked):
    """Statystyki jednej strony i jednej frazy."""
    linked.update_sync(synced_from=TODAY - timedelta(days=400), synced_origins=[ORIGIN])
    values = {"property": linked, "date": TODAY, "page": PAGE, "clicks": 3, "impressions": 40, "position": 4.5}
    PagePerformance.objects.create(**values)
    QueryPerformance.objects.create(**values, query="<i>buty zimowe</i>")


def test_shows_report(admin_client, project, data):
    content = admin_client.get(URL, {"project": project.pk, "period": 7}).content.decode()
    assert "&lt;i&gt;buty zimowe&lt;/i&gt;" in content
    assert "<i>buty zimowe</i>" not in content
    assert f'title="{PAGE}"' in content
    assert "poprzednich 7 dni" in content


def test_page_report(admin_client, project, data):
    content = admin_client.get(URL, {"project": project.pk, "page": PAGE}).content.decode()
    assert f"Strona: {PAGE}" in content
    assert "buty zimowe" in content
    assert "Pokaż wszystkie strony" in content


@pytest.mark.parametrize("page", [f"{ORIGIN}/nie-ma", "\x00"])
def test_unknown_page_renders(admin_client, data, page):
    assert admin_client.get(URL, {"page": page}).status_code == 200


def test_project_without_data_links_to_integration(admin_client, project):
    content = admin_client.get(URL).content.decode()
    assert "nie ma jeszcze danych z Google" in content
    assert f"{reverse('searchconsole:properties')}?project={project.pk}" in content


def test_renders_without_projects(admin_client):
    assert "Brak projektów" in admin_client.get(URL).content.decode()


def test_requires_view_project_permission(client, staff, data):
    assert client.get(URL).status_code == 403
    staff("view_project")
    assert client.get(URL).status_code == 200


def test_anonymous_redirected_to_login(client):
    assert reverse("admin:login") in client.get(URL)["Location"]
