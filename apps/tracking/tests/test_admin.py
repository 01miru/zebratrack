import pytest
from django.contrib.auth.models import Permission, User
from django.urls import reverse

from apps.tracking.models import Project

pytestmark = pytest.mark.django_db


def test_admin_requires_login(client):
    assert client.get("/admin/").status_code == 302


@pytest.mark.parametrize(
    "model", ["project", "pageview", "advisit", "conversion", "conversionitem", "booksytrace", "botvisit"]
)
def test_changelists_render(admin_client, project, model):
    assert admin_client.get(reverse(f"admin:tracking_{model}_changelist")).status_code == 200


def test_project_list_links_to_seo_dashboard(admin_client, project):
    response = admin_client.get(reverse("admin:tracking_project_changelist"))
    assert f"{reverse('analytics:seo_dashboard')}?project={project.pk}" in response.content.decode()


@pytest.mark.parametrize("model", ["pageview", "conversion", "botvisit"])
def test_collected_data_is_read_only(admin_client, model):
    assert admin_client.get(reverse(f"admin:tracking_{model}_add")).status_code == 403


def test_change_page_shows_install_snippet(admin_client, project, settings):
    settings.ZEBRATRACK_PUBLIC_URL = "https://api.example.test"
    response = admin_client.get(reverse("admin:tracking_project_change", args=[project.pk]))
    expected = (
        f"&lt;script async src=&quot;https://api.example.test/collect/zebratrack/{project.public_key}.js&quot;&gt;"
    )
    assert expected in response.content.decode()


def test_change_page_shows_bot_plugin_settings(admin_client, project, settings):
    settings.ZEBRATRACK_PUBLIC_URL = "https://api.example.test"
    content = admin_client.get(reverse("admin:tracking_project_change", args=[project.pk])).content.decode()
    assert "https://api.example.test/collect/bot" in content
    assert project.ingest_key in content


def test_change_page_links_wordpress_plugin(admin_client, project):
    content = admin_client.get(reverse("admin:tracking_project_change", args=[project.pk])).content.decode()
    assert reverse("admin:tracking_project_wordpress_plugin", args=[project.pk]) in content


def test_change_page_links_prestashop_module(admin_client, project):
    content = admin_client.get(reverse("admin:tracking_project_change", args=[project.pk])).content.decode()
    assert reverse("admin:tracking_project_prestashop_module", args=[project.pk]) in content


def test_add_page_has_no_install_snippet(admin_client):
    response = admin_client.get(reverse("admin:tracking_project_add"))
    assert "zt-install-snippet" not in response.content.decode()


def test_project_list_shows_script_url(admin_client, project, settings):
    settings.ZEBRATRACK_PUBLIC_URL = "https://api.example.test"
    response = admin_client.get(reverse("admin:tracking_project_changelist"))
    assert f"https://api.example.test/collect/zebratrack/{project.public_key}.js" in response.content.decode()


@pytest.fixture
def new_project_data():
    return {
        "name": "Nowa witryna",
        "is_active": "on",
        "privacy_mode": "consent",
        "origins-TOTAL_FORMS": "1",
        "origins-INITIAL_FORMS": "0",
        "origins-0-origin": "https://nowa.example.test",
        "_save": "1",
    }


def test_adding_project_redirects_to_change_page(admin_client, new_project_data):
    response = admin_client.post(reverse("admin:tracking_project_add"), new_project_data)
    project = Project.objects.get(name="Nowa witryna")
    assert response.status_code == 302
    assert response["Location"] == reverse("admin:tracking_project_change", args=[project.pk])


def test_adding_project_without_view_permission_skips_change_page(client, new_project_data):
    user = User.objects.create_user("dodajacy", password="x", is_staff=True)  # noqa: S106
    user.user_permissions.add(
        Permission.objects.get(codename="add_project"),
        Permission.objects.get(codename="add_projectorigin"),
    )
    client.force_login(user)
    response = client.post(reverse("admin:tracking_project_add"), new_project_data)
    assert response.status_code == 302
    assert response["Location"] == reverse("admin:index")
    assert Project.objects.filter(name="Nowa witryna").exists()
