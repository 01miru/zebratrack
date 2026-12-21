import io
import zipfile

import pytest
from django.contrib.auth.models import Permission, User
from django.urls import reverse

pytestmark = pytest.mark.django_db


@pytest.fixture
def plugin_url(project):
    return reverse("admin:tracking_project_wordpress_plugin", args=[project.pk])


@pytest.fixture
def staff_client(client):
    def login(*codenames):
        user = User.objects.create_user("redaktor", password="x", is_staff=True)  # noqa: S106
        user.user_permissions.add(*Permission.objects.filter(codename__in=codenames))
        client.force_login(user)
        return client

    return login


def test_returns_zip_attachment(admin_client, plugin_url, project):
    result = admin_client.get(plugin_url)
    assert result.status_code == 200
    assert result["Content-Type"] == "application/zip"
    assert result["Content-Disposition"] == f'attachment; filename="zebratrack-ai-bots-projekt-{project.pk}.zip"'
    assert "no-store" in result["Cache-Control"]
    assert result.content.startswith(b"PK")


def test_zip_config_points_to_project_script(admin_client, plugin_url, project):
    with zipfile.ZipFile(io.BytesIO(admin_client.get(plugin_url).content)) as zf:
        config = zf.read("zebratrack-ai-bots/config.php").decode()
    assert f"/collect/zebratrack/{project.public_key}.js'" in config


def test_requires_login(client, plugin_url):
    result = client.get(plugin_url)
    assert result.status_code == 302
    assert reverse("admin:login") in result["Location"]


def test_requires_project_view_permission(staff_client, plugin_url):
    assert staff_client().get(plugin_url).status_code == 403


def test_view_permission_is_enough(staff_client, plugin_url):
    assert staff_client("view_project").get(plugin_url).status_code == 200


def test_missing_project_not_found(admin_client):
    url = reverse("admin:tracking_project_wordpress_plugin", args=[999999])
    assert admin_client.get(url).status_code == 404


def test_post_not_allowed(admin_client, plugin_url):
    assert admin_client.post(plugin_url).status_code == 405
