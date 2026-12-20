import pytest
from django.urls import reverse

pytestmark = pytest.mark.django_db


def test_admin_requires_login(client):
    assert client.get("/admin/").status_code == 302


@pytest.mark.parametrize("model", ["project", "pageview", "advisit", "conversion", "conversionitem", "booksytrace"])
def test_changelists_render(admin_client, project, model):
    assert admin_client.get(reverse(f"admin:tracking_{model}_changelist")).status_code == 200


def test_project_list_links_to_seo_dashboard(admin_client, project):
    response = admin_client.get(reverse("admin:tracking_project_changelist"))
    assert f"{reverse('analytics:seo_dashboard')}?project={project.pk}" in response.content.decode()


@pytest.mark.parametrize("model", ["pageview", "conversion"])
def test_collected_data_is_read_only(admin_client, model):
    assert admin_client.get(reverse(f"admin:tracking_{model}_add")).status_code == 403
