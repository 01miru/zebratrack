import pytest
from django.contrib.auth.models import Permission, User
from django.urls import reverse
from django.utils import timezone

from apps.seo.models import SeoCrawl, SeoIssue

from ..conftest import ORIGIN

pytestmark = pytest.mark.django_db
URL = reverse("seo_panel:audit")


def test_anonymous_redirected_to_login(client):
    response = client.get(URL)
    assert response.status_code == 302
    assert reverse("admin:login") in response["Location"]


def test_staff_needs_view_project_permission(client, project):
    staff = User.objects.create_user("staff", password="x", is_staff=True)
    client.force_login(staff)
    assert client.get(URL).status_code == 403
    staff.user_permissions.add(Permission.objects.get(codename="view_project"))
    assert client.get(URL).status_code == 200


def test_no_projects(admin_client):
    response = admin_client.get(URL)
    assert "Brak projektów" in response.content.decode()
    assert "report" not in response.context


def test_project_without_sites(admin_client, other_project):
    response = admin_client.get(URL, {"project": other_project.pk})
    assert response.templates[0].name == "seo/audit.html"
    assert "nie ma dozwolonych witryn" in response.content.decode()


def test_crawl_button_hidden_for_pending_site_and_without_permission(admin_client, client, project):
    SeoCrawl.objects.create(project=project, origin=ORIGIN)
    content = admin_client.get(URL, {"project": project.pk}).content.decode()
    assert content.count("Uruchom audyt") == 1  # tylko druga witryna
    assert "W kolejce" in content

    staff = User.objects.create_user("staff", password="x", is_staff=True)
    staff.user_permissions.add(Permission.objects.get(codename="view_project"))
    client.force_login(staff)
    assert "Uruchom audyt" not in client.get(URL, {"project": project.pk}).content.decode()


def test_renders_sites_and_rules_with_links(admin_client, project, other_project, make_page):
    page = make_page(1)
    SeoIssue.objects.create(page=page, rule=SeoIssue.Rule.META_MISSING, severity="high")
    SeoCrawl.objects.create(
        project=project, origin=ORIGIN, status="failed", error="Brak mapy", finished_at=timezone.now()
    )
    response = admin_client.get(URL, {"project": project.pk})
    content = response.content.decode()
    assert response.context["form"].initial == {"project": project}
    assert ORIGIN in content
    assert "Brak meta description" in content
    assert f"page__project__id__exact={project.pk}&amp;rule__exact=meta_missing" in content
    assert "Brak mapy" in content


def test_selects_first_project_by_default(admin_client, project, other_project):
    response = admin_client.get(URL, {"project": "abc"})
    assert response.context["report"].project == other_project


def test_no_issues_message_depends_on_finished_crawl(admin_client, project):
    params = {"project": project.pk}
    assert "Nie wykryto problemów" not in admin_client.get(URL, params).content.decode()
    SeoCrawl.objects.create(project=project, origin=ORIGIN, status="finished", finished_at=timezone.now())
    assert "Nie wykryto problemów" in admin_client.get(URL, params).content.decode()
