import pytest
from django.contrib.auth.models import Permission, User
from django.urls import reverse

from apps.seo.models import SeoCrawl

from ..conftest import ORIGIN

pytestmark = pytest.mark.django_db
URL = reverse("seo_panel:crawl")


def test_queues_crawl_and_redirects_to_audit(admin_client, project):
    response = admin_client.post(URL, {"project": project.pk, "origin": ORIGIN}, follow=True)
    assert response.redirect_chain == [(f"{reverse('seo_panel:audit')}?project={project.pk}", 302)]
    assert SeoCrawl.objects.get().origin == ORIGIN
    assert "jest w kolejce" in response.content.decode()


def test_foreign_origin_shows_error(admin_client, project):
    response = admin_client.post(URL, {"project": project.pk, "origin": "https://obcy.test"}, follow=True)
    assert not SeoCrawl.objects.exists()
    assert "nie należy do aktywnego projektu" in response.content.decode()


def test_unknown_project_is_not_found(admin_client):
    assert admin_client.post(URL, {"project": 999, "origin": ORIGIN}).status_code == 404


def test_get_not_allowed(admin_client):
    assert admin_client.get(URL).status_code == 405


def test_requires_add_crawl_permission(client, project):
    staff = User.objects.create_user("staff", password="x", is_staff=True)
    client.force_login(staff)
    assert client.post(URL, {"project": project.pk, "origin": ORIGIN}).status_code == 403
    staff.user_permissions.add(Permission.objects.get(codename="add_seocrawl"))
    assert client.post(URL, {"project": project.pk, "origin": ORIGIN}).status_code == 302


def test_anonymous_redirected_to_login(client, project):
    response = client.post(URL, {"project": project.pk, "origin": ORIGIN})
    assert reverse("admin:login") in response["Location"]
