import pytest
from django.urls import reverse

from apps.searchconsole.models import SearchConsoleProperty

pytestmark = pytest.mark.django_db


@pytest.fixture
def url(linked):
    """Adres odpięcia usługi."""
    return reverse("searchconsole:unlink", args=[linked.project.pk, linked.pk])


def test_unlinks_and_redirects(admin_client, project, google, url):
    response = admin_client.post(url)
    assert response["Location"] == f"{reverse('searchconsole:properties')}?project={project.pk}"
    assert not SearchConsoleProperty.objects.exists()


def test_property_of_other_project_is_not_found(admin_client, project, linked):
    url = reverse("searchconsole:unlink", args=[project.pk + 1, linked.pk])
    assert admin_client.post(url).status_code == 404
    assert SearchConsoleProperty.objects.exists()


def test_get_not_allowed(admin_client, url):
    assert admin_client.get(url).status_code == 405


def test_requires_delete_permission(client, staff, url):
    assert client.post(url).status_code == 403
    staff("delete_searchconsoleproperty")
    assert client.post(url).status_code == 302
