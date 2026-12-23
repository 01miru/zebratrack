import pytest
from django.contrib.auth.models import Permission, User
from django.urls import reverse

pytestmark = pytest.mark.django_db
URL = reverse("analytics:seo_pdf")


def test_pdf_button_in_report_form(admin_client, project):
    html = admin_client.get(reverse("analytics:seo_dashboard")).content.decode()
    assert f'formaction="{URL}"' in html
    assert "Pobierz PDF" in html


def test_no_button_without_projects(admin_client):
    assert "Pobierz PDF" not in admin_client.get(reverse("analytics:seo_dashboard")).content.decode()


def test_anonymous_redirected_to_login(client):
    response = client.get(URL)
    assert response.status_code == 302
    assert reverse("admin:login") in response["Location"]


def test_requires_view_project_permission(client, project):
    staff = User.objects.create_user("staff", is_staff=True)
    client.force_login(staff)
    params = {"project": project.pk, "period": 7}
    assert client.get(URL, params).status_code == 403
    staff.user_permissions.add(Permission.objects.get(codename="view_project"))
    assert client.get(URL, params).status_code == 200


@pytest.mark.parametrize("params", [{}, {"project": "99999", "period": 7}, {"period": 28}])
def test_does_not_fall_back_to_first_project(admin_client, project, params):
    assert admin_client.get(URL, params).status_code == 400


def test_rejects_unsupported_period(admin_client, project):
    assert admin_client.get(URL, {"project": project.pk, "period": 365}).status_code == 400


@pytest.mark.parametrize("days", [7, 28, 90])
def test_pdf_attachment(admin_client, project, days):
    response = admin_client.get(URL, {"project": project.pk, "period": days})
    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert (
        response["Content-Disposition"]
        == f'attachment; filename="zebratrack-sklep-{project.pk}-2026-12-20-{days}dni.pdf"'
    )
    assert "private" in response["Cache-Control"]
    assert response.content.startswith(b"%PDF-")
